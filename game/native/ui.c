// The interface's share of the shim: the type atlas, clipping, the clipboard and game controllers.
#define GL_GLEXT_PROTOTYPES
#include <SDL3/SDL.h>
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

extern const int32_t hg_at_type; // the list of units is in gfx.c

// One byte of distance per texel, kept on a unit where nothing else binds.
void hg_type(int32_t w, int32_t h, const uint8_t *d, size_t n) {
  static GLuint t; if (n < (size_t)w * h) return; if (!t) glGenTextures(1, &t);
  glActiveTexture(GL_TEXTURE0 + hg_at_type); glBindTexture(GL_TEXTURE_2D, t); glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
  glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, w, h, 0, GL_RED, GL_UNSIGNED_BYTE, d); glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, 2); glGenerateMipmap(GL_TEXTURE_2D);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}
// Keeps drawing inside a box measured from the bottom left. A negative width lifts the limit.
void hg_clip(int32_t x, int32_t y, int32_t w, int32_t h) { if (w < 0) { glDisable(GL_SCISSOR_TEST); return; } glEnable(GL_SCISSOR_TEST); glScissor(x, y, w, h < 0 ? 0 : h); }

int32_t hs_paste(uint8_t *b, size_t n) {
  if (!SDL_HasClipboardText()) return 0; char *t = SDL_GetClipboardText(); size_t k = t ? strlen(t) : 0; if (k > n) k = n; if (k) memcpy(b, t, k); SDL_free(t); return (int32_t)k;
}
void hs_copy(const uint8_t *b, size_t n) { char *t = SDL_malloc(n + 1); memcpy(t, b, n); t[n] = 0; SDL_SetClipboardText(t); SDL_free(t); }

// Swaps in a private file beside the old one, so neither a crash nor another user sees half of it.
int32_t hs_keep(const uint8_t *p, size_t pn, const uint8_t *d, size_t n) {
  char a[4096], b[4110]; if (pn >= sizeof a) return 0; memcpy(a, p, pn); a[pn] = 0; snprintf(b, sizeof b, "%s.new", a); unlink(b);
  int f = open(b, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600); if (f < 0) return 0;
  size_t k = 0; while (k < n) { ssize_t r = write(f, d + k, n - k); if (r <= 0) break; k += (size_t)r; }
  int ok = k == n; if (close(f)) ok = 0; if (ok && !rename(b, a)) return 1; unlink(b); return 0;
}
void hs_full(int32_t on) { int n; SDL_Window **w = SDL_GetWindows(&n); if (w && n) SDL_SetWindowFullscreen(w[0], on != 0); SDL_free(w); }

/* A controller, if one is plugged in: both sticks, both triggers, and the buttons as bits. */
static SDL_Gamepad *stick;
static int look_again;
int32_t hs_pad(float *m, size_t n) {
  if (n < 8) return 0;
  if (stick && !SDL_GamepadConnected(stick)) { SDL_CloseGamepad(stick); stick = 0; }
  if (!stick) {
    if (look_again-- > 0) return 0;
    look_again = 90;
    if (!SDL_WasInit(SDL_INIT_GAMEPAD) && !SDL_InitSubSystem(SDL_INIT_GAMEPAD)) { look_again = 1 << 30; return 0; }
    int k = 0; SDL_JoystickID *ids = SDL_GetGamepads(&k);
    if (ids && k > 0) stick = SDL_OpenGamepad(ids[0]);
    SDL_free(ids);
    if (!stick) return 0;
  }
  for (int i = 0; i < 6; i++) m[i] = SDL_GetGamepadAxis(stick, (SDL_GamepadAxis)i) / 32767.0f;
  uint32_t b = 0;
  for (int i = 0; i < 15; i++) if (SDL_GetGamepadButton(stick, (SDL_GamepadButton)i)) b |= 1u << i;
  m[6] = (float)b;
  return 1;
}
void hs_warp(float x, float y) { SDL_Window *win = SDL_GL_GetCurrentWindow(); if (!win) return; float d = SDL_GetWindowPixelDensity(win); if (d > 0) SDL_WarpMouseInWindow(win, x / d, y / d); }
