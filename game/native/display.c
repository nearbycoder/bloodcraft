// The window on the screen: which screens there are, what they offer, and how the window sits on one.
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <SDL3/SDL.h>
#include "gl.h"
static SDL_Window *mine(void) { return SDL_GL_GetCurrentWindow(); }
static void add(char *b, size_t n, size_t *at, const char *f, ...) {
  va_list a; va_start(a, f); int k = SDL_vsnprintf(b + *at, n - *at, f, a); va_end(a);
  if (k > 0 && *at + (size_t)k < n) *at += (size_t)k; else b[*at] = 0;
}
// A mode's size is in the desktop's units; what it holds in real pixels is that times its density.
static int wide(const SDL_DisplayMode *m) { return (int)(m->w * m->pixel_density + 0.5f); }
static int high(const SDL_DisplayMode *m) { return (int)(m->h * m->pixel_density + 0.5f); }
// "screen NAME" then "mode W H HZx100", its own first, for every screen.
int32_t hd_screens(uint8_t *o, size_t n) {
  if (!n) return 0;
  char *b = (char *)o; size_t at = 0; int k = 0; b[0] = 0; SDL_DisplayID *all = SDL_GetDisplays(&k);
  for (int i = 0; all && i < k && i < 16; i++) {
    const char *name = SDL_GetDisplayName(all[i]); char t[96]; SDL_strlcpy(t, name && *name ? name : "Screen", sizeof t);
    for (char *c = t; *c; c++) if ((unsigned char)*c < 32) *c = ' ';
    add(b, n, &at, "screen %s\n", t);
    const SDL_DisplayMode *own = SDL_GetDesktopDisplayMode(all[i]);
    if (own) add(b, n, &at, "mode %d %d %d\n", wide(own), high(own), (int)(own->refresh_rate * 100 + 0.5f));
    int c = 0; SDL_DisplayMode **m = SDL_GetFullscreenDisplayModes(all[i], &c);
    for (int j = 0; m && j < c && j < 400; j++) add(b, n, &at, "mode %d %d %d\n", wide(m[j]), high(m[j]), (int)(m[j]->refresh_rate * 100 + 0.5f));
    SDL_free(m);
  }
  SDL_free(all); return (int32_t)at;
}
#ifdef _WIN32
// Windows leaves a window as large as it is told and where it is, with its title above the edge of the screen if need be. One
// that can't be seen whole fills the screen instead, and one that hangs over the edge comes back to the middle.
static void whole(SDL_Window *win, int w, int h) {
  SDL_DisplayID d = SDL_GetDisplayForWindow(win); SDL_Rect r; int t = 0, l = 0, b = 0, e = 0, x, y; if (!SDL_GetDisplayUsableBounds(d, &r)) return;
  SDL_GetWindowBordersSize(win, &t, &l, &b, &e);
  if (w + l + e > r.w || h + t + b > r.h) { SDL_SetWindowSize(win, SDL_min(w, r.w * 4 / 5), SDL_min(h, r.h * 4 / 5)); SDL_SetWindowPosition(win, SDL_WINDOWPOS_CENTERED_DISPLAY(d), SDL_WINDOWPOS_CENTERED_DISPLAY(d)); SDL_SyncWindow(win); SDL_MaximizeWindow(win); return; }
  SDL_SyncWindow(win); SDL_GetWindowPosition(win, &x, &y);
  if (x - l < r.x || y - t < r.y || x + w + e > r.x + r.w || y + h + b > r.y + r.h) SDL_SetWindowPosition(win, r.x + (r.w - w + l - e) / 2, r.y + (r.h - h + t - b) / 2);
}
#endif
// how: 0 a window of w by h pixels, 1 over the whole screen as it is, 2 the screen itself switched to w by h at hz100.
// 1 when it took. A desktop may refuse or bend any of this, so hd_now has the last word.
int32_t hd_show(int32_t how, int32_t screen, int32_t w, int32_t h, int32_t hz100) {
  SDL_Window *win = mine(); if (!win) return 0;
  if (PHONE) return 1; // it has the whole screen and no other choice
  // A window nobody is to see, as in a test, only changes size: filling a screen would show it.
  if (SDL_GetWindowFlags(win) & SDL_WINDOW_HIDDEN) { if (!how && w > 0 && h > 0) SDL_SetWindowSize(win, w, h); return 1; }
  int k = 0; SDL_DisplayID *all = SDL_GetDisplays(&k); SDL_DisplayID to = all && k ? all[screen >= 0 && screen < k ? screen : 0] : 0; SDL_free(all);
  bool ok = true;
  if (how == 0) {
    ok = SDL_SetWindowFullscreen(win, false); SDL_SyncWindow(win);
    float d = SDL_GetWindowPixelDensity(win); if (d <= 0) d = 1;
    if (w > 0 && h > 0) { SDL_RestoreWindow(win); ok = SDL_SetWindowSize(win, (int)(w / d + 0.5f), (int)(h / d + 0.5f)) && ok; }
#ifdef _WIN32
    if (w > 0 && h > 0) whole(win, w, h);
#endif
    // Wayland lets no program choose its place, and says so; that is no failure.
    if (to && SDL_GetDisplayForWindow(win) != to) SDL_SetWindowPosition(win, SDL_WINDOWPOS_CENTERED_DISPLAY(to), SDL_WINDOWPOS_CENTERED_DISPLAY(to));
  } else {
    const SDL_DisplayMode *pick = NULL; SDL_DisplayMode near; int c = 0; SDL_DisplayMode **m = NULL;
    if (how == 2 && to) {
      m = SDL_GetFullscreenDisplayModes(to, &c); int best = 1 << 30;
      for (int j = 0; m && j < c; j++) if (wide(m[j]) == w && high(m[j]) == h) { int off = abs((int)(m[j]->refresh_rate * 100 + 0.5f) - hz100); if (off < best) { best = off; pick = m[j]; } }
      if (!pick && SDL_GetClosestFullscreenDisplayMode(to, w, h, hz100 / 100.0f, true, &near)) pick = &near;
      if (!pick) ok = false;
    }
    if (to && SDL_GetDisplayForWindow(win) != to) { SDL_SetWindowFullscreen(win, false); SDL_SetWindowPosition(win, SDL_WINDOWPOS_CENTERED_DISPLAY(to), SDL_WINDOWPOS_CENTERED_DISPLAY(to)); SDL_SyncWindow(win); }
    ok = SDL_SetWindowFullscreenMode(win, pick) && ok; ok = SDL_SetWindowFullscreen(win, true) && ok; SDL_free(m);
  }
  SDL_SyncWindow(win); return ok;
}
// how, screen, pixels wide and high, hz times 100, in front, density times 100, whether minimized or hidden
int32_t hd_now(int32_t *o, size_t n) {
  SDL_Window *win = mine(); if (!win || n < 8) return 0;
  SDL_WindowFlags f = SDL_GetWindowFlags(win); SDL_DisplayID at = SDL_GetDisplayForWindow(win); int k = 0, w = 0, h = 0; SDL_DisplayID *all = SDL_GetDisplays(&k);
  o[1] = 0; for (int i = 0; all && i < k; i++) if (all[i] == at) o[1] = i;
  SDL_free(all); SDL_GetWindowSizeInPixels(win, &w, &h);
  o[0] = !(f & SDL_WINDOW_FULLSCREEN) ? 0 : SDL_GetWindowFullscreenMode(win) ? 2 : 1; o[2] = w; o[3] = h;
  const SDL_DisplayMode *m = SDL_GetCurrentDisplayMode(at); o[4] = m ? (int)(m->refresh_rate * 100 + 0.5f) : 0;
  o[5] = (f & SDL_WINDOW_INPUT_FOCUS) != 0; o[6] = (int)(SDL_GetWindowPixelDensity(win) * 100 + 0.5f); o[7] = (f & (SDL_WINDOW_MINIMIZED | SDL_WINDOW_HIDDEN | SDL_WINDOW_OCCLUDED)) != 0;
  return 1;
}
// 0 off, 1 on, -1 adaptive. Answers what holds now: a driver may know no adaptive, or insist.
int32_t hd_sync(int32_t how) { if (!SDL_GL_SetSwapInterval(how) && how == -1) SDL_GL_SetSwapInterval(1); int k = 0; SDL_GL_GetSwapInterval(&k); return k; }
// What the desktop is set to: 1 light, 2 dark, 0 when it does not say.
int32_t hd_theme(void) { SDL_SystemTheme t = SDL_GetSystemTheme(); return t == SDL_SYSTEM_THEME_LIGHT ? 1 : t == SDL_SYSTEM_THEME_DARK ? 2 : 0; }
#if WEB
double hw_not_before; // milliseconds, as SDL counts them: the next picture may not come sooner; see hw_wait_picture
void hd_rest(uint64_t ns) { hw_not_before = (double)(SDL_GetTicksNS() + ns) / 1e6; }
#else
void hd_rest(uint64_t ns) { SDL_DelayPrecise(ns); }
#endif
