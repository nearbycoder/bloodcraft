// Window, OpenGL and audio. Sockets are in net.c and ctl.c, plugin loading in plug.c, and what only a
// server with no window needs in serve.c.
// Everything crosses as numbers or (pointer, length) pairs. No game rules live here.
#define _GNU_SOURCE
#include <time.h>
#include <SDL3/SDL.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gl.h"
#if WEB
#include <emscripten.h>
#endif
#include "port.h"

extern const int32_t hg_at_work; // the list of units is in gfx.c

typedef const uint8_t *B;
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }

// ---- window and input ----
static SDL_Window *win; static SDL_GLContext ctx; static SDL_AudioStream *audio;
static float wheel; static uint8_t pressed[512]; static uint32_t clicks; static int quit;
static char typed[256]; static size_t typed_n;
void touch_begin(int hidden); void touch_frame(void); void touch_event(const SDL_Event *e);    // touch.c

void hs_icon(SDL_Window *win);    // in icon.c
#ifdef _WIN32
// Windows asks before it shuts down or logs off. No, not yet, is the answer, with the reason on its screen: then the game
// closes as if its window had been, saves, and is gone a moment later.
static bool SDLCALL asked(void *x, MSG *m) {
  (void)x; if (m->message != WM_QUERYENDSESSION) return true;
  ShutdownBlockReasonCreate(m->hwnd, L"Saving your world"); quit = 1; return false;
}
static void win_begin(void) { SDL_SetWindowsMessageHook(asked, NULL); }
// Windows counts a window in the screen's own dots and opens it as large as it is told. So what is asked for grows with the
// screen's scale, as on a Mac, and where that doesn't fit, title and all, the window fills the screen.
static SDL_WindowFlags fit(int32_t *w, int32_t *h) {
  SDL_DisplayID d = SDL_GetPrimaryDisplay(); SDL_Rect r; float s = SDL_GetDisplayContentScale(d); if (s < 1) s = 1;
  *w = (int32_t)((float)*w * s); *h = (int32_t)((float)*h * s); if (!SDL_GetDisplayUsableBounds(d, &r)) return 0;
  int side = (int)(16 * s), top = (int)(40 * s); if (*w + side <= r.w && *h + top <= r.h) return 0;
  *w = SDL_min(*w, r.w * 4 / 5); *h = SDL_min(*h, r.h * 4 / 5); return SDL_WINDOW_MAXIMIZED; // the size it has when it is made smaller again
}
#endif
static int32_t no_window(const char *what, int32_t hidden) {
  char why[256]; snprintf(why, sizeof why, "%s: %s", what, SDL_GetError()); fprintf(stderr, "%s\n", why);
#ifdef __APPLE__    // elsewhere the launcher says it
  if (!hidden) SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Bloodcraft can't open its window", why, NULL);
#endif
  (void)hidden; return 0;
}
void pad_event(const SDL_Event *e); // in pad.c
void hs_life(void);               // in life.c
int32_t hs_open(int32_t w, int32_t h, int32_t hidden) {
#ifdef __APPLE__
  if (hidden) SDL_SetHint(SDL_HINT_MAC_BACKGROUND_APP, "1"); // no icon in the Dock; its windows stay hidden
#elif defined(_WIN32)
  win_begin();
#else
  if (hidden) SDL_SetHint(SDL_HINT_VIDEO_DRIVER, "offscreen");
#endif
  SDL_SetAppMetadata("Bloodcraft", NULL, "bloodcraft");    // so the desktop finds the entry and icon of tools/desktop, and the volume mixer the name
  if (!PHONE || WEB) SDL_SetHint(SDL_HINT_ENABLE_SCREEN_KEYBOARD, "0"); // the game brings its own: see letters.blood
  if (PHONE) hs_life();
  touch_begin(hidden);
  if (!SDL_Init(hidden ? SDL_INIT_VIDEO : SDL_INIT_VIDEO | SDL_INIT_AUDIO)) return no_window("SDL", hidden);
  int es = PHONE || SDL_getenv("BLOODCRAFT_ES");
  SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 3); SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, es ? 0 : 3);
  SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, es ? SDL_GL_CONTEXT_PROFILE_ES : SDL_GL_CONTEXT_PROFILE_CORE);
  SDL_WindowFlags large = 0;
#ifdef _WIN32
  if (!hidden) large = fit(&w, &h);
#endif
  win = SDL_CreateWindow("Bloodcraft", w, h, large | SDL_WINDOW_OPENGL | SDL_WINDOW_RESIZABLE | (SDL_getenv("BLOODCRAFT_COARSE") ? 0 : SDL_WINDOW_HIGH_PIXEL_DENSITY) | (WEB ? 0 : PHONE ? SDL_WINDOW_FULLSCREEN : hidden ? SDL_WINDOW_HIDDEN : 0));
  if (!win || !(ctx = SDL_GL_CreateContext(win))) return no_window("window", hidden);
  const char *lack = gl_ready(); if (lack) { SDL_SetError("this graphics driver has no %s, which OpenGL 3.3 promises", lack); return no_window("window", hidden); }
#if !defined(__APPLE__) && !PHONE    // there the app has its own, assets/icon.icns
  if (!hidden) hs_icon(win);
#endif
  es_begin(); SDL_GL_SetSwapInterval(hidden ? 0 : 1);
  if (!PHONE || WEB) SDL_StartTextInput(win); // which would put the keyboard on a phone's screen
  if (!hidden) {
    // The color of dusk, from the first moment: programs and pictures take a while to get ready.
    glClearColor(0.11f, 0.05f, 0.08f, 1); glClear(GL_COLOR_BUFFER_BIT); SDL_GL_SwapWindow(win);
    SDL_AudioSpec s = {SDL_AUDIO_F32, 2, 44100};
    audio = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &s, NULL, NULL);
    if (audio) SDL_ResumeAudioStreamDevice(audio);
  }
  return 1;
}
// A keyboard on a phone's screen sends what it corrects at once: a backspace for each letter, then the word. A key that comes
// again before the picture is drawn, and letters after a backspace, wait for the next picture, or they would be lost or change places.
static SDL_Event kept; static int keeps; static char kept_text[256];
static int next_event(SDL_Event *e) { if (!keeps) return SDL_PollEvent(e); *e = kept; keeps = 0; return 1; }
static int waits(const SDL_Event *e) {
  int again = e->type == SDL_EVENT_KEY_DOWN && !e->key.repeat && e->key.scancode < 512 && pressed[e->key.scancode] == 1;
  if (!again && !(e->type == SDL_EVENT_TEXT_INPUT && pressed[SDL_SCANCODE_BACKSPACE])) return 0;
  kept = *e; keeps = 1;
  if (e->type == SDL_EVENT_TEXT_INPUT) { SDL_strlcpy(kept_text, e->text.text, sizeof kept_text); kept.text.text = kept_text; }    // SDL's own copy is gone by then
  return 1;
}
// m: dx dy wheel x y held clicked width height quit
int32_t hs_pump(uint8_t *keys, size_t kn, uint8_t *hits, size_t hn, float *m, size_t mn, uint8_t *text, size_t tn) {
  if (kn < 512 || hn < 512 || mn < 10) return -1;
  memset(pressed, 0, 512); wheel = 0; clicks = 0; typed_n = 0; touch_frame();
  SDL_Event e;
  while (next_event(&e)) {
    if (waits(&e)) break;
    pad_event(&e);
    if (e.type == SDL_EVENT_QUIT || e.type == SDL_EVENT_WINDOW_CLOSE_REQUESTED) quit = 1; // it has one window anybody sees
    else if (e.type == SDL_EVENT_KEY_DOWN && e.key.scancode == SDL_SCANCODE_AC_BACK) pressed[SDL_SCANCODE_ESCAPE] = 1;    // a phone's own way back
    else if (e.type == SDL_EVENT_KEY_DOWN && e.key.scancode < 512) pressed[e.key.scancode] = e.key.repeat ? 2 : 1;
    else if (e.type == SDL_EVENT_MOUSE_WHEEL) wheel += e.wheel.y;
    else if (e.type == SDL_EVENT_MOUSE_BUTTON_DOWN) clicks |= 1u << e.button.button;
    else if (e.type == SDL_EVENT_TEXT_INPUT) { size_t n = strlen(e.text.text); if (typed_n + n < sizeof typed) { memcpy(typed + typed_n, e.text.text, n); typed_n += n; } }
    else touch_event(&e);
  }
#if WEB
  // Escape gives the mouse back without the page hearing of the key.
  static int had; int has = EM_ASM_INT({ return !!document.pointerLockElement; }); if (had && !has && SDL_GetWindowRelativeMouseMode(win)) pressed[SDL_SCANCODE_ESCAPE] = 1;
  had = has;
#endif
  int n; const bool *k = SDL_GetKeyboardState(&n);
  for (int i = 0; i < 512; i++) { keys[i] = i < n && k[i]; hits[i] = pressed[i]; }
  if (PHONE) { keys[SDL_SCANCODE_ESCAPE] |= keys[SDL_SCANCODE_AC_BACK]; hits[SDL_SCANCODE_ESCAPE] |= hits[SDL_SCANCODE_AC_BACK]; } // the way back on Android
  float dx, dy, x, y; uint32_t held = SDL_GetMouseState(&x, &y); SDL_GetRelativeMouseState(&dx, &dy);
  int w, h; SDL_GetWindowSizeInPixels(win, &w, &h); float d = SDL_GetWindowPixelDensity(win);
  m[0] = dx; m[1] = dy; m[2] = wheel; m[3] = x * d; m[4] = y * d; m[5] = (float)(held << 1); m[6] = (float)clicks; m[7] = (float)w; m[8] = (float)h; m[9] = (float)quit;
  size_t c = typed_n < tn ? typed_n : tn; memcpy(text, typed, c); return (int32_t)c;
}
void hs_grab(int32_t on) { SDL_SetWindowRelativeMouseMode(win, on != 0); }
void hs_cursor(int32_t on) { if (on) SDL_ShowCursor(); else SDL_HideCursor(); }
void hs_swap(void) {
  static int missed; if (SDL_GL_SwapWindow(win)) { missed = 0;
#if WEB
    hw_wait_picture();
#endif
    return; }
  if (!missed++) fprintf(stderr, "bloodcraft: a picture didn't reach the screen: %s\n", SDL_GetError());
}
void hg_last(void); // in programs.c
void hs_close(void) { hg_last(); SDL_Quit(); }
// Time this thread has really worked, which a busy machine does not stretch.
#if WEB
uint64_t hs_worked_ns(void) { return SDL_GetTicksNS() - (uint64_t)(hw_waited * 1e6); }
#else
uint64_t hs_worked_ns(void) { struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
#endif
// ---- which speakers ----
static SDL_AudioDeviceID on; static const SDL_AudioSpec spec = {SDL_AUDIO_F32, 2, 44100};
// Their names, one to a line.
int32_t hs_audio_list(uint8_t *o, size_t n) {
  int k = 0; size_t at = 0; SDL_AudioDeviceID *all = SDL_GetAudioPlaybackDevices(&k);
  for (int i = 0; all && i < k; i++) { const char *t = SDL_GetAudioDeviceName(all[i]); size_t l = t ? strlen(t) : 0; if (!l || at + l + 1 > n) continue; for (size_t j = 0; j < l; j++) o[at++] = (unsigned char)t[j] < 32 ? ' ' : (uint8_t)t[j]; o[at++] = '\n'; }
  SDL_free(all); return (int32_t)at;
}
// Moves the sound to the device of that name, or to the computer's own choice when it is empty or isn't there.
// Asked now and then, so headphones taken out and put back are followed. 1 when it moved.
int32_t hs_audio_use(const uint8_t *p, size_t n) {
  char want[256]; int k = 0; SDL_AudioDeviceID to = 0; if (!SDL_WasInit(SDL_INIT_AUDIO)) return 0; cstr(want, sizeof want, p, n);
  SDL_AudioDeviceID *all = want[0] ? SDL_GetAudioPlaybackDevices(&k) : NULL;
  for (int i = 0; all && i < k; i++) { const char *t = SDL_GetAudioDeviceName(all[i]); if (t && !strcmp(t, want)) { to = all[i]; break; } }
  SDL_free(all); if (audio && to == on) return 0;
  SDL_AudioStream *next = SDL_OpenAudioDeviceStream(to ? to : SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &spec, NULL, NULL);
  if (!next) return 0;
  if (audio) SDL_DestroyAudioStream(audio);
  audio = next; on = to; SDL_ResumeAudioStreamDevice(audio); return 1;
}
void hs_mute(int32_t on) { if (audio) { if (on) SDL_PauseAudioStreamDevice(audio); else SDL_ResumeAudioStreamDevice(audio); } }
int32_t hs_audio_room(void) { return audio ? 44100 / 12 - SDL_GetAudioStreamQueued(audio) / 8 : 0; }
void hs_audio_put(const float *p, size_t n) { if (audio) SDL_PutAudioStreamData(audio, p, (int)(n * 4)); }

// ---- OpenGL ----
static GLuint quad_ib; static size_t quad_cap;
uint32_t hg_there(uint32_t p); // in programs.c
static GLuint cur;
static struct { GLuint p; char n[24]; GLint l; } locs[1024];
static GLint loc(B n, size_t c) {
  char b[24]; cstr(b, sizeof b, n, c); uint32_t h = cur * 97; for (char *s = b; *s; s++) h = h * 31 + (uint8_t)*s;
  for (int k = 0; k < 8; k++) { uint32_t i = (h + (uint32_t)k) & 1023; if (locs[i].p == cur && !strcmp(locs[i].n, b)) return locs[i].l; if (!locs[i].p) { locs[i].p = cur; strcpy(locs[i].n, b); return locs[i].l = glGetUniformLocation(cur, b); } }
  return glGetUniformLocation(cur, b);
}
void hg_forget(void) { memset(locs, 0, sizeof locs); }
void hg_use(uint32_t p) { es_refused("by the time another takes over"); cur = p = hg_there(p); glUseProgram(p); }
void hg_vec(B n, size_t c, float x, float y, float z, float w) { if (c == 6 && !memcmp(n, "origin", 6)) glVertexAttrib4f(1, x, y, z, w); else if (cur) glUniform4f(loc(n, c), x, y, z, w); }
void hg_int(B n, size_t c, int32_t v) { if (cur) glUniform1i(loc(n, c), v); }
void hg_mat(B n, size_t c, const float *m, size_t k) { if (cur && k >= 16) glUniformMatrix4fv(loc(n, c), 1, GL_FALSE, m); }

static void quads(size_t q) {
  if (!quad_ib) glGenBuffers(1, &quad_ib);
  glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, quad_ib);
  if (q <= quad_cap) return;
  size_t c = 65536; while (c < q) c *= 2;
  uint32_t *d = malloc(c * 24);
  for (size_t i = 0; i < c; i++) { uint32_t v = (uint32_t)i * 4, *o = d + i * 6; o[0] = v; o[1] = v + 1; o[2] = v + 2; o[3] = v; o[4] = v + 2; o[5] = v + 3; }
  glBufferData(GL_ELEMENT_ARRAY_BUFFER, c * 24, d, GL_STATIC_DRAW); free(d); quad_cap = c;
}
void hg_quads(size_t q) { quads(q); } // for arena.c
// A chunk mesh is a VAO in the low half of the id and its buffer in the high half.
uint64_t hg_mesh(const uint32_t *d, size_t n) {
  GLuint a, b; glGenVertexArrays(1, &a); glGenBuffers(1, &b); glBindVertexArray(a); quads(n / 8);
  glBindBuffer(GL_ARRAY_BUFFER, b); glBufferData(GL_ARRAY_BUFFER, n * 4, d, GL_STATIC_DRAW);
  glEnableVertexAttribArray(0); glVertexAttribIPointer(0, 2, GL_UNSIGNED_INT, 8, 0); glBindVertexArray(0);
  return (uint64_t)b << 32 | a;
}
void hg_mesh_free(uint64_t m) { GLuint a = (GLuint)m, b = (GLuint)(m >> 32); glDeleteVertexArrays(1, &a); glDeleteBuffers(1, &b); }
void hg_mesh_draw(uint64_t m, uint32_t words) { glBindVertexArray((GLuint)m); quads(words / 8); glDrawElements(GL_TRIANGLES, (GLsizei)(words / 8 * 6), GL_UNSIGNED_INT, 0); }
// Quads in the body format (pos3 normal3 color4) that stay on the card. Freed like a chunk mesh.
uint64_t hg_solid(const float *d, size_t n) {
  GLuint a, b; glGenVertexArrays(1, &a); glGenBuffers(1, &b); glBindVertexArray(a); quads(n / 40);
  glBindBuffer(GL_ARRAY_BUFFER, b); glBufferData(GL_ARRAY_BUFFER, n * 4, d, GL_STATIC_DRAW);
  for (int i = 0; i < 3; i++) { glEnableVertexAttribArray(i); glVertexAttribPointer(i, i < 2 ? 3 : 4, GL_FLOAT, GL_FALSE, 40, (void *)(intptr_t)(i * 12)); }
  glBindVertexArray(0); return (uint64_t)b << 32 | a;
}
void hg_solid_draw(uint64_t m, uint32_t floats) { glBindVertexArray((GLuint)m); quads(floats / 40); glDrawElements(GL_TRIANGLES, (GLsizei)(floats / 40 * 6), GL_UNSIGNED_INT, 0); }
// Streamed quads. kind 0: pos3 normal3 color4. kind 1: pos2 uv2 color4 layer1 extra4. kind 2: like 0, kept for hg_again instead of drawn.
static GLuint body_va;
void hg_stream(int32_t kind, const float *d, size_t n) {
  static GLuint va[2], vb[2]; if (!n) return; int k = kind & 1, st = k ? 13 : 10; if (k) es_refused("before the interface");
  if (!va[k]) { glGenVertexArrays(1, &va[k]); glGenBuffers(1, &vb[k]); }
  glBindVertexArray(va[k]); quads(n / st / 4); glBindBuffer(GL_ARRAY_BUFFER, vb[k]); glBufferData(GL_ARRAY_BUFFER, n * 4, d, GL_STREAM_DRAW);
  int sz[5] = {k ? 2 : 3, k ? 2 : 3, 4, 1, 4}, off = 0;
  for (int i = 0; i < (k ? 5 : 3); i++) { glEnableVertexAttribArray(i); glVertexAttribPointer(i, sz[i], GL_FLOAT, GL_FALSE, st * 4, (void *)(intptr_t)(off * 4)); off += sz[i]; }
  if (kind == 2) { body_va = va[k]; return; }
  glDrawElements(GL_TRIANGLES, (GLsizei)(n / st / 4 * 6), GL_UNSIGNED_INT, 0); if (k) es_refused("drawing the interface");
}
// Draws numbers `from` to `to` of the last bodies streamed, without sending them again.
void hg_again(uint32_t from, uint32_t to) { if (to > from && body_va) { glBindVertexArray(body_va); glDrawElements(GL_TRIANGLES, (GLsizei)((to - from) / 40 * 6), GL_UNSIGNED_INT, (void *)(uintptr_t)(from / 40 * 24)); } }
void hg_fullscreen(void) { static GLuint v; if (!v) glGenVertexArrays(1, &v); glBindVertexArray(v); glDrawArrays(GL_TRIANGLES, 0, 3); }
// Targets: 0 shadow, 1 scene (HDR), 2 and 3 blur, 4 finished frame.
static struct { GLuint fb, tex, depth; int w, h; } tg[5];
void hg_target(int32_t i, int32_t w, int32_t h) {
  if (i < 0 || i > 4) return;
  if (!tg[i].fb || tg[i].w != w || tg[i].h != h) {
    if (tg[i].fb) { glDeleteFramebuffers(1, &tg[i].fb); glDeleteTextures(1, &tg[i].tex); if (tg[i].depth) glDeleteTextures(1, &tg[i].depth); tg[i].depth = 0; }
    tg[i].w = w; tg[i].h = h; glGenFramebuffers(1, &tg[i].fb); glBindFramebuffer(GL_FRAMEBUFFER, tg[i].fb); glActiveTexture(GL_TEXTURE0 + hg_at_work);
    glGenTextures(1, &tg[i].tex); glBindTexture(GL_TEXTURE_2D, tg[i].tex);
    GLenum f = i == 0 ? GL_DEPTH_COMPONENT24 : i == 4 ? GL_RGBA8 : GL_RGBA16F;
    glTexImage2D(GL_TEXTURE_2D, 0, f, w, h, 0, i ? GL_RGBA : GL_DEPTH_COMPONENT, GL_FLOAT, NULL);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    if (i == 0) {
      glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_MODE, GL_COMPARE_REF_TO_TEXTURE);
      glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, tg[i].tex, 0); glDrawBuffer(GL_NONE);
    } else {
      glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tg[i].tex, 0);
      if (i == 1) {
        glGenTextures(1, &tg[i].depth); glBindTexture(GL_TEXTURE_2D, tg[i].depth);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_DEPTH_COMPONENT24, w, h, 0, GL_DEPTH_COMPONENT, GL_FLOAT, NULL);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, tg[i].depth, 0);
      }
    }
  }
  glBindFramebuffer(GL_FRAMEBUFFER, tg[i].fb); glViewport(0, 0, w, h);
}
void hg_bind(int32_t unit, int32_t i) { if (i >= 0 && i < 5) { glActiveTexture(GL_TEXTURE0 + unit); glBindSampler(unit, 0); glBindTexture(GL_TEXTURE_2D, tg[i].tex); } }
void hg_present(int32_t w, int32_t h) { glBindFramebuffer(GL_READ_FRAMEBUFFER, tg[4].fb); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0); glBlitFramebuffer(0, 0, tg[4].w, tg[4].h, 0, 0, w, h, GL_COLOR_BUFFER_BIT, GL_NEAREST); }
void hg_clear(float r, float g, float b) { glDepthMask(1); glClearColor(r, g, b, 1); glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT); }
// bit 0 depth test, 1 depth write, 2 blend, 3 cull, 4 depth bias
void hg_state(int32_t f) {
  (f & 1 ? glEnable : glDisable)(GL_DEPTH_TEST); glDepthMask(f & 2 ? 1 : 0); glDepthFunc(GL_LESS); (f & 4 ? glEnable : glDisable)(GL_BLEND); (f & 8 ? glEnable : glDisable)(GL_CULL_FACE); (f & 16 ? glEnable : glDisable)(GL_POLYGON_OFFSET_FILL);
  glPolygonOffset(2.0f, 4.0f); glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
}
// The frame buffer the finished view is in, for whoever wants a copy.
uint32_t hg_stage(int32_t *w, int32_t *h) { *w = tg[4].w; *h = tg[4].h; return tg[4].fb; }
int32_t hg_read(uint8_t *o, size_t n) {
  size_t row = (size_t)tg[4].w * 4, h = tg[4].h; if (n < row * h) return 0;
  glBindFramebuffer(GL_READ_FRAMEBUFFER, tg[4].fb); glReadPixels(0, 0, tg[4].w, tg[4].h, GL_RGBA, GL_UNSIGNED_BYTE, o);
  uint8_t *t = malloc(row); for (size_t y = 0; y < h / 2; y++) { memcpy(t, o + y * row, row); memcpy(o + y * row, o + (h - 1 - y) * row, row); memcpy(o + (h - 1 - y) * row, t, row); } free(t);
  for (size_t i = 3; i < row * h; i += 4) o[i] = 255;
  return (int32_t)glGetError() == 0;
}

// A big picture put together from small ones, top row first. Only taking it waits for the GPU, which matters when many share it.
static GLuint film_fb, film_tex; static int film_w, film_h;
void hg_film(int32_t w, int32_t h) {
  if (!film_fb) { glGenFramebuffers(1, &film_fb); glGenTextures(1, &film_tex); }
  glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, film_tex); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
  glBindFramebuffer(GL_FRAMEBUFFER, film_fb); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, film_tex, 0); film_w = w; film_h = h;
}
void hg_film_put(int32_t x, int32_t y) {
  int w = tg[4].w, h = tg[4].h; if (!film_fb || x < 0 || y < 0 || x + w > film_w || y + h > film_h) return;
  glDisable(GL_SCISSOR_TEST); glBindFramebuffer(GL_READ_FRAMEBUFFER, tg[4].fb); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, film_fb);
  glBlitFramebuffer(0, 0, w, h, x, y + h, x + w, y, GL_COLOR_BUFFER_BIT, GL_NEAREST);
}
int32_t hg_film_take(uint8_t *o, size_t n) {
  if (!film_fb || n < (size_t)film_w * film_h * 4) return 0;
  glBindFramebuffer(GL_READ_FRAMEBUFFER, film_fb); glReadPixels(0, 0, film_w, film_h, GL_RGBA, GL_UNSIGNED_BYTE, o);
  for (size_t i = 3; i < (size_t)film_w * film_h * 4; i += 4) o[i] = 255;
  return glGetError() == 0;
}

// Every finished picture, one after another, raw and bottom row first: into a pipe that tools/film.py turns into a film.
// Several are on their way at once. Waiting for each before drawing the next would cost a whole turn of a shared graphics chip a picture.
enum { REELS = 8 };
static FILE *reel; static struct { GLuint b; size_t n; GLsync s; } reels[REELS]; static unsigned reel_in, reel_out;
static int reel_write(void) {
  int i = reel_out++ % REELS; glClientWaitSync(reels[i].s, GL_SYNC_FLUSH_COMMANDS_BIT, 20000000000ull); glDeleteSync(reels[i].s); reels[i].s = 0;
  glBindBuffer(GL_PIXEL_PACK_BUFFER, reels[i].b); void *p = glMapBufferRange(GL_PIXEL_PACK_BUFFER, 0, reels[i].n, GL_MAP_READ_BIT);
  int ok = p && fwrite(p, 1, reels[i].n, reel) == reels[i].n; if (p) glUnmapBuffer(GL_PIXEL_PACK_BUFFER); glBindBuffer(GL_PIXEL_PACK_BUFFER, 0); return ok;
}
int32_t hg_reel(const uint8_t *p, size_t n) {
  char path[1024]; int ok = 1; if (reel) { while (reel_out != reel_in) ok &= reel_write(); fclose(reel); reel = NULL; } if (!n) return ok; if (n >= sizeof path) return 0;
  memcpy(path, p, n); path[n] = 0;
#ifndef _WIN32 // which has no such signal: a write to a closed pipe just fails
  signal(SIGPIPE, SIG_IGN);
#endif
  reel = fopen(path, "wb"); return reel != NULL;
}
int32_t hg_reel_put(void) {
  int ok = 1; if (!reel) return 0; if (reel_in - reel_out == REELS) ok = reel_write();
  int i = reel_in++ % REELS; size_t n = (size_t)tg[4].w * tg[4].h * 4; if (!reels[i].b) glGenBuffers(1, &reels[i].b);
  glBindBuffer(GL_PIXEL_PACK_BUFFER, reels[i].b); if (reels[i].n != n) { glBufferData(GL_PIXEL_PACK_BUFFER, n, NULL, GL_STREAM_READ); reels[i].n = n; }
  glBindFramebuffer(GL_READ_FRAMEBUFFER, tg[4].fb); glPixelStorei(GL_PACK_ALIGNMENT, 4); glReadPixels(0, 0, tg[4].w, tg[4].h, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
  glBindBuffer(GL_PIXEL_PACK_BUFFER, 0); reels[i].s = glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE, 0); glFlush(); return ok;
}
