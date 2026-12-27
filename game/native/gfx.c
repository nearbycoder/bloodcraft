// Render surfaces, the block of values every shader shares, the light volume, and GPU timing.
// Surfaces are named by number; game/frame.blood says what each one holds.
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "gl.h"
#include "port.h"

// Every texture unit the game uses, and the one place that says so. The third word is the sampler that reads it: each new
// program gets those set by name (hg_wire_up), so shaders and Blood code never say a number. C code writes
// `glActiveTexture(GL_TEXTURE0 + hg_at_wall)` with `extern const int32_t hg_at_wall;`. A number given twice does not
// compile, and tools/units.py finds units used by number elsewhere. A computer promises 48 and a phone only 32 (an iPhone has no
// more), so all 32 are taken: whoever needs another shares one, as those do that bind theirs right before they draw.
#define UNITS(X) \
  X(atlas, 0, "atlas") X(shadow, 1, "shadow") X(lightvol, 2, "lightvol") X(skylut, 3, "skylut") X(noise, 4, "noise") X(scene, 5, "scene") \
  X(depth, 6, "depth") X(near_far, 7, "near_far") X(occl, 8, "occl") X(shafts, 9, "shafts") X(clouds, 10, "clouds") X(shadow_raw, 11, "shadow_raw") \
  X(past, 12, "past") X(expo, 13, "expo") X(glare, 14, "glare") /* surfaces: hg_tex reaches this far */ \
  X(work, 15, "") /* whoever makes a surface, shrinks a view or paints: bound and done with */ X(type, 16, "type") X(skins, 17, "skins") X(relief, 18, "relief") X(icons, 19, "icons") \
  X(pics0, 20, "pics0") X(pics1, 21, "pics1") X(veil, 22, "veil") X(paint, 23, "herd") /* art.c, painting blocks; pelt.c, for each draw */ \
  X(book, 24, "book") X(tiles, 26, "tiles") X(pic, 27, "pic") X(wall, 28, "wall") X(shelf, 29, "shelf") X(live, 30, "live") /* shelf.c */ \
  X(mirror, 25, "mirror") X(cards, 31, "cards") /* the Character page */
#define X(name, unit, sampler) extern const int32_t hg_at_##name; const int32_t hg_at_##name = unit;
UNITS(X)
#undef X
#define X(name, unit, sampler) case unit:
void hg_units_differ(int32_t u) { switch (u) { UNITS(X) default: break; } }
#undef X
enum { PLAIN_ONES = 40, SURFACES = PLAIN_ONES * 2, FBOS = 128 };
static struct { GLuint tex; int w, h, layers, fmt; } sf[SURFACES];
static struct { GLuint fb; int c0, c1, d, layer; } fbs[FBOS]; static int nfbs;
static GLuint raw;
// A second set of surfaces, for the view through a gate: the same numbers mean other surfaces while it is on. The noise
// tile (1) is shared. Pictures of the view are only drawn inside `crop`, a part of the screen from 0 to 1.
static int bank; static float crop[4] = {0, 0, 1, 1};
static int banked(int i) { return bank && i >= 0 && i != 1 && i < PLAIN_ONES ? i + PLAIN_ONES : i; }

static void drop_fbos(int s) {
  for (int i = 0; i < nfbs;) if (fbs[i].c0 == s || fbs[i].c1 == s || fbs[i].d == s) { glDeleteFramebuffers(1, &fbs[i].fb); fbs[i] = fbs[--nfbs]; } else i++;
}
// fmt: 0 RGBA16F, 1 RGBA8, 2 R8, 3 R11G11B10F, 4 depth, 5 depth with comparison, 6 R16F, 7 RG16F, 8 R32F. +16 repeats, +32 nearest.
// layers above 0 makes an array. Does nothing if the surface already looks like this; returns 1 when it was made anew.
int32_t hg_surface(int32_t i, int32_t w, int32_t h, int32_t layers, int32_t fmt) {
  i = banked(i);
  if (i < 0 || i >= SURFACES || w < 1 || h < 1) return 0;
  if (sf[i].tex && sf[i].w == w && sf[i].h == h && sf[i].layers == layers && sf[i].fmt == fmt) return 0;
  if (sf[i].tex) { drop_fbos(i); glDeleteTextures(1, &sf[i].tex); }
  static const GLenum in[] = {GL_RGBA16F, GL_RGBA8, GL_R8, GL_R11F_G11F_B10F, GL_DEPTH_COMPONENT24, GL_DEPTH_COMPONENT24, GL_R16F, GL_RG16F, GL_R32F};
  int f = fmt & 15, near = fmt & 32 || f == 4; GLenum t = layers ? GL_TEXTURE_2D_ARRAY : GL_TEXTURE_2D, e = f == 4 || f == 5 ? GL_DEPTH_COMPONENT : GL_RGBA; if (f > 8) f = 0;
  glGenTextures(1, &sf[i].tex); glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindTexture(t, sf[i].tex);
  if (layers) glTexImage3D(t, 0, es_float((GLint)in[f]), w, h, layers, 0, e, GL_FLOAT, NULL); else glTexImage2D(t, 0, es_float((GLint)in[f]), w, h, 0, e, GL_FLOAT, NULL);
  glTexParameteri(t, GL_TEXTURE_MIN_FILTER, near ? GL_NEAREST : GL_LINEAR); glTexParameteri(t, GL_TEXTURE_MAG_FILTER, near ? GL_NEAREST : GL_LINEAR);
  GLint wrap = fmt & 16 ? GL_REPEAT : GL_CLAMP_TO_EDGE; glTexParameteri(t, GL_TEXTURE_WRAP_S, wrap); glTexParameteri(t, GL_TEXTURE_WRAP_T, wrap);
  if (f == 5) glTexParameteri(t, GL_TEXTURE_COMPARE_MODE, GL_COMPARE_REF_TO_TEXTURE);
  sf[i].w = w; sf[i].h = h; sf[i].layers = layers; sf[i].fmt = fmt; return 1;
}
// Draws into up to two colors and a depth, -1 for none. `layer` picks a layer of an array depth.
void hg_into(int32_t c0, int32_t c1, int32_t d, int32_t layer) {
  int whole = c0 == 2 || c0 < 0; c0 = banked(c0); c1 = banked(c1); d = banked(d);
  int s = c0 >= 0 ? c0 : d; if (s < 0 || s >= SURFACES || c1 >= SURFACES || d >= SURFACES) return;
  int k = 0; while (k < nfbs && !(fbs[k].c0 == c0 && fbs[k].c1 == c1 && fbs[k].d == d && fbs[k].layer == layer)) k++;
  if (k == nfbs) {
    if (nfbs == FBOS) { drop_fbos(fbs[0].c0 >= 0 ? fbs[0].c0 : fbs[0].d); }
    k = nfbs++; fbs[k].c0 = c0; fbs[k].c1 = c1; fbs[k].d = d; fbs[k].layer = layer; glGenFramebuffers(1, &fbs[k].fb); glBindFramebuffer(GL_FRAMEBUFFER, fbs[k].fb);
    GLenum bufs[2] = {GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1};
    if (c0 >= 0) glFramebufferTexture2D(GL_FRAMEBUFFER, bufs[0], GL_TEXTURE_2D, sf[c0].tex, 0);
    if (c1 >= 0) glFramebufferTexture2D(GL_FRAMEBUFFER, bufs[1], GL_TEXTURE_2D, sf[c1].tex, 0);
    if (d >= 0) { if (sf[d].layers) glFramebufferTextureLayer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, sf[d].tex, 0, layer); else glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, sf[d].tex, 0); }
    if (c0 < 0) { glDrawBuffer(GL_NONE); glReadBuffer(GL_NONE); } else glDrawBuffers(c1 >= 0 ? 2 : 1, bufs);
    GLenum st = glCheckFramebufferStatus(GL_FRAMEBUFFER); if (st != GL_FRAMEBUFFER_COMPLETE) es_note("surface %d/%d/%d: framebuffer 0x%x", c0, c1, d, st);
  }
  glBindFramebuffer(GL_FRAMEBUFFER, fbs[k].fb); glViewport(0, 0, sf[s].w, sf[s].h);
  if (bank && !whole) {
    int x = (int)(crop[0] * (float)sf[s].w), y = (int)(crop[1] * (float)sf[s].h);
    glEnable(GL_SCISSOR_TEST); glScissor(x, y, (int)(crop[2] * (float)sf[s].w) - x + 1, (int)(crop[3] * (float)sf[s].h) - y + 1);
  } else glDisable(GL_SCISSOR_TEST);
}
// Draws into one color that is about to be painted over whole. A chip that draws in tiles would fetch what was there first,
// unless it is told that nothing of it is wanted. Others only lose time by being told.
void hg_over(int32_t i) { hg_into(i, -1, -1, 0); if (es_tiles) { glClearColor(0, 0, 0, 0); glClear(GL_COLOR_BUFFER_BIT); } }
// Reads a surface through a texture unit. `plain` reads depth as numbers instead of comparisons.
void hg_tex(int32_t unit, int32_t i, int32_t plain) {
  i = banked(i);
  if (i < 0 || i >= SURFACES || unit < 0 || unit >= hg_at_work) return;
  if (!raw) { glGenSamplers(1, &raw); glSamplerParameteri(raw, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glSamplerParameteri(raw, GL_TEXTURE_MAG_FILTER, GL_NEAREST); glSamplerParameteri(raw, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glSamplerParameteri(raw, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE); }
  glActiveTexture(GL_TEXTURE0 + unit); glBindTexture(sf[i].layers ? GL_TEXTURE_2D_ARRAY : GL_TEXTURE_2D, sf[i].tex); glBindSampler(unit, plain ? raw : 0);
}
void hg_veil(int32_t i) { if (i < 0 || i >= SURFACES) return; glActiveTexture(GL_TEXTURE0 + hg_at_veil); glBindTexture(GL_TEXTURE_2D, sf[i].tex); glBindSampler((GLuint)hg_at_veil, 0); }
// Copies depth between two surfaces of one size.
void hg_copy_depth(int32_t from, int32_t to) {
  hg_into(-1, -1, to, 0); GLint dst; glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &dst); hg_into(-1, -1, from, 0);
  glBindFramebuffer(GL_DRAW_FRAMEBUFFER, (GLuint)dst); glDepthMask(1); from = banked(from); to = banked(to); glBlitFramebuffer(0, 0, sf[from].w, sf[from].h, 0, 0, sf[to].w, sf[to].h, GL_DEPTH_BUFFER_BIT, GL_NEAREST);
}
// Copies one layer of an array of depths onto another. Not to be used where hg_can_copy says no.
int32_t hg_can_copy(void) { return es_copies(); }
void hg_copy_layer(int32_t i, int32_t from, int32_t to) {
  int at = banked(i); if (es_depths(sf[at].tex, from, to, sf[at].w, sf[at].h)) { hg_into(-1, -1, i, to); glDepthMask(1); glDisable(GL_SCISSOR_TEST); return; }
  GLint src; hg_into(-1, -1, i, from); glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &src); hg_into(-1, -1, i, es_spoilt("blit") ? 0 : to); i = at;
  glBindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)src); glDepthMask(1); glDisable(GL_SCISSOR_TEST); glBlitFramebuffer(0, 0, sf[i].w, sf[i].h, 0, 0, sf[i].w, sf[i].h, GL_DEPTH_BUFFER_BIT, GL_NEAREST);
}
void hg_wipe(int32_t color, int32_t depth) { glDepthMask(1); glClearColor(0, 0, 0, 0); glClear((color ? GL_COLOR_BUFFER_BIT : 0) | (depth ? GL_DEPTH_BUFFER_BIT : 0)); }
// Blending: 0 off, 1 over, 2 add, 3 mix by a constant, 4 times the shader's second color plus its first. Depth test: 0 off, 1 nearer, 2 nearer or equal.
void hg_mode(int32_t blend, int32_t test, int32_t write, int32_t cull, int32_t bias, float k) {
  (blend ? glEnable : glDisable)(GL_BLEND); (test ? glEnable : glDisable)(GL_DEPTH_TEST); glDepthFunc(test == 2 ? GL_LEQUAL : GL_LESS); glDepthMask(write != 0);
  (cull ? glEnable : glDisable)(GL_CULL_FACE); (bias ? glEnable : glDisable)(GL_POLYGON_OFFSET_FILL); glPolygonOffset(1.5f, 2.0f);
  if (blend == 2) glBlendFunc(GL_ONE, GL_ONE); else if (blend == 4) glBlendFunc(GL_ONE, es_two ? GL_SRC1_COLOR : GL_SRC_ALPHA); else if (blend == 3) { glBlendColor(k, k, k, k); glBlendFunc(GL_CONSTANT_ALPHA, GL_ONE_MINUS_CONSTANT_ALPHA); } else glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
}
// The values every shader shares, laid out as `Frame` in light_shaders.blood.
void hg_shared(const float *d, size_t n) {
  static GLuint b; if (!b) glGenBuffers(1, &b);
  glBindBuffer(GL_UNIFORM_BUFFER, b); glBufferData(GL_UNIFORM_BUFFER, (GLsizeiptr)(n * 4), d, GL_STREAM_DRAW); glBindBufferBase(GL_UNIFORM_BUFFER, 0, b);
}
// The first ones draw before there is a frame. A shader that names `Frame` and finds nothing there ends the game on some
// computers (Apple's software renderer does), even if it never reads it. So it finds zeros.
void hg_zeros(void) { static int done; if (!done) { static const float none[1024]; done = 1; hg_shared(none, 1024); } }
// Called for each new program (programs.c), so nobody has to set which unit a texture is on.
void hg_wire_up(uint32_t p) {
#define X(name, unit, sampler) {sampler, unit},
  // The far land borrows two units right before it draws (horizon.c). Until then both of its pictures would be on unit 0, and a
  // program with two kinds of picture on one unit can't be drawn with.
  const struct { const char *n; int u; } at[] = {UNITS(X) {"tracts", hg_at_paint}, {"covered", hg_at_work}};
#undef X
  GLint was; glGetIntegerv(GL_CURRENT_PROGRAM, &was); glUseProgram(p);
  for (size_t i = 0; i < sizeof at / sizeof *at; i++) if (at[i].n[0]) { GLint l = glGetUniformLocation(p, at[i].n); if (l >= 0) glUniform1i(l, at[i].u); }
  GLuint b = glGetUniformBlockIndex(p, "Frame"); if (b != GL_INVALID_INDEX) glUniformBlockBinding(p, b, 0); glUseProgram(glIsProgram((GLuint)was) ? (GLuint)was : 0); // it may have been freed while in use
}

// ---- light volume: sky and lamp light for each cell, wrapped around the player ----
static GLuint vols[2]; static int vws[2], vhs[2], which;
#define vol vols[which]
#define vw vws[which]
#define vh vhs[which]
extern void hg_horizon_side(int32_t k);
// Chooses the set of surfaces, the light volume and the far land everything after this uses.
void hg_bank(int32_t surfaces, int32_t volume) { bank = surfaces != 0; which = volume != 0; hg_horizon_side(volume); if (!bank) glDisable(GL_SCISSOR_TEST); }
void hg_crop(float x0, float y0, float x1, float y1) { crop[0] = x0; crop[1] = y0; crop[2] = x1; crop[3] = y1; }
// Leaves out what lies behind the plane `cut` in the block and body programs.
void hg_cut(int32_t on) { if (on || !hg_es || !es_spoilt("cut")) es_switch(GL_CLIP_DISTANCE0, on); }
// How many layers of each chunk's column in a volume may hold something else than open sky.
static uint8_t deep[2][1024];
int32_t hg_volume(int32_t unit, int32_t w, int32_t h) {
  glActiveTexture(GL_TEXTURE0 + (GLenum)unit); int fresh = !vol || vw != w || vh != h;
  if (fresh) {
    if (vol) glDeleteTextures(1, &vol); glGenTextures(1, &vol); glBindTexture(GL_TEXTURE_3D, vol); vw = w; vh = h; memset(deep[which], 255, sizeof deep[which]);
    glTexImage3D(GL_TEXTURE_3D, 0, GL_RGBA4, w, w, h, 0, GL_RGBA, GL_UNSIGNED_SHORT_4_4_4_4, NULL);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_S, GL_REPEAT); glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_T, GL_REPEAT); glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE);
  }
  glBindTexture(GL_TEXTURE_3D, vol); return fresh;
}
// From layer `tall` up there is only open sky. What is there already isn't sent again, which is most of the work.
void hg_volume_put(int32_t cx, int32_t cz, const uint16_t *d, size_t n, int32_t tall) {
  if (!vol || n < (size_t)(256 * vh)) return; int c = vw / 16;
  uint8_t *was = &deep[which][((cz % c + c) % c * c + (cx % c + c) % c) & 1023]; int layers = tall > *was ? tall : *was; if (layers > vh) layers = vh;
  *was = (uint8_t)(tall < 0 ? 0 : tall > 255 ? 255 : tall); if (layers < 1) return;
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindTexture(GL_TEXTURE_3D, vol); glPixelStorei(GL_UNPACK_ALIGNMENT, 2);
  glTexSubImage3D(GL_TEXTURE_3D, 0, ((cx % c + c) % c) * 16, ((cz % c + c) % c) * 16, 0, 16, 16, layers, GL_RGBA, GL_UNSIGNED_SHORT_4_4_4_4, d); glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
}

// Pictures for moving things, 128 by 128. See game/skin.blood.
void hg_skin(uint32_t layer, const uint8_t *d, size_t n) {
  enum { S = 128, L = 64 }; static GLuint t; if (layer >= L || (d && n < S * S * 4)) return;
  glActiveTexture(GL_TEXTURE0 + hg_at_skins);
  if (!t) {
    glGenTextures(1, &t); glBindTexture(GL_TEXTURE_2D_ARRAY, t); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_LEVEL, 3);
    for (int i = 0; i < 4; i++) glTexImage3D(GL_TEXTURE_2D_ARRAY, i, GL_SRGB8_ALPHA8, S >> i, S >> i, L, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_NEAREST_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  }
  glBindTexture(GL_TEXTURE_2D_ARRAY, t); glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
  if (!d) return;
  // Smaller copies keep the color and glow of the pixels that are there: a hole never darkens its neighbors, or makes them shine.
  static uint8_t a[S * S * 4]; memcpy(a, d, sizeof a);
  for (int l = 0, s = S; l < 4; l++, s /= 2) {
    glTexSubImage3D(GL_TEXTURE_2D_ARRAY, l, 0, 0, (GLint)layer, s, s, 1, GL_RGBA, GL_UNSIGNED_BYTE, a);
    for (int y = 0; y < s / 2; y++) for (int x = 0; x < s / 2; x++) {
      int c[4] = {0}, k = 0; for (int q = 0; q < 4; q++) { const uint8_t *p = a + ((y * 2 + q / 2) * s + x * 2 + (q & 1)) * 4; if (p[3] < 128) continue; k++; for (int i = 0; i < 4; i++) c[i] += p[i]; }
      uint8_t *o = a + (y * (s / 2) + x) * 4; for (int i = 0; i < 4; i++) o[i] = k < 2 ? 0 : (uint8_t)(c[i] / k);
    }
  }
}

// ---- timing: a mark is the moment the GPU finished everything before it ----
enum { RING = 5, MARKS = 24, KEEP = 180 };
static GLuint tq[RING][MARKS]; static uint8_t used[RING][MARKS]; static int ring, timing; static float past[MARKS][KEEP]; static int np[MARKS];
// 1 asks the chip's own clock, which costs next to nothing. 2 is for chips that have none to ask, as on a Mac: it waits at every
// mark for the chip to be done and looks at the computer's clock. That slows the game, so only the performance test does it.
void hg_timing(int32_t on) { timing = on; memset(np, 0, sizeof np); }
static float ms_now(void) { static struct timespec t0; struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); if (!t0.tv_sec) t0 = t; return (float)((double)(t.tv_sec - t0.tv_sec) * 1e3 + (double)(t.tv_nsec - t0.tv_nsec) / 1e6); }
static void mark_waiting(int32_t k) {
  static float from, last; if (k < 0 || k >= MARKS) return;
  if (k == 0 && last > from) past[0][np[0]++ % KEEP] = last - from;
  glFinish(); float t = ms_now(); if (k == 0) from = t; else past[k][np[k]++ % KEEP] = t - last;
  last = t;
}
// Whether the chip's clock can be asked and runs. A driver may have the call and always answer 0.
int32_t hg_clocked(void) {
  static int ok = -1; if (ok >= 0) return ok; if (!es_timed()) return ok = 0;
  GLuint q[2]; GLuint64 a = 0, b = 0; glGenQueries(2, q); glQueryCounter(q[0], GL_TIMESTAMP); glFinish(); glQueryCounter(q[1], GL_TIMESTAMP); glFinish();
  glGetQueryObjectui64v(q[0], GL_QUERY_RESULT, &a); glGetQueryObjectui64v(q[1], GL_QUERY_RESULT, &b); return ok = a && b > a;
}
void hg_arena_turn(void); // in arena.c
void hg_part_over(int32_t k); // in firsts.c
void hg_mark(int32_t k) {
  if (hg_tally.watch) hg_part_over(k);
  if (!k && !bank) hg_arena_turn();
  if (timing == 2 && !bank) { mark_waiting(k); return; }
  if (bank || !timing || !es_timed() || k < 0 || k >= MARKS) return;
  if (!tq[0][0]) glGenQueries(RING * MARKS, &tq[0][0]);
  if (k == 0) {
    ring = (ring + 1) % RING; GLuint64 t0 = 0, last = 0;
    for (int i = 0; i < MARKS; i++) if (used[ring][i]) { GLuint64 t; glGetQueryObjectui64v(tq[ring][i], GL_QUERY_RESULT, &t); if (!i) t0 = t; else past[i][np[i]++ % KEEP] = (float)(t - last) / 1e6f; last = t; used[ring][i] = 0; }
    if (last > t0) past[0][np[0]++ % KEEP] = (float)(last - t0) / 1e6f;
  }
  glQueryCounter(tq[ring][k], GL_TIMESTAMP); used[ring][k] = 1;
}
static int by(const void *a, const void *b) { float x = *(const float *)a, y = *(const float *)b; return (x > y) - (x < y); }
// Milliseconds for each mark since the one before it: the median, then the fastest quarter's edge. Mark 0 is the whole frame. With
// room for 24 more, those are averages without the slowest fiftieth, for what isn't done in every frame.
int32_t hg_times(float *o, size_t n) {
  int c = 0; for (int i = 0; i < MARKS && (size_t)(i * 2 + 1) < n; i++) {
    int m = np[i] < KEEP ? np[i] : KEEP; float v[KEEP]; memcpy(v, past[i], sizeof(float) * (size_t)m); qsort(v, (size_t)m, sizeof(float), by);
    o[i * 2] = m ? v[m / 2] : -1; o[i * 2 + 1] = m ? v[m / 4] : -1; if (m) c = i + 1;
    if ((size_t)(MARKS * 2 + i) < n) { double sum = 0; int k = m - m / 50; for (int j = 0; j < k; j++) sum += v[j]; o[MARKS * 2 + i] = k ? (float)(sum / k) : -1; }
  }
  return c;
}
// How long the GPU last took between a start and an end, in milliseconds; below zero before the first answer.
float hg_span(int32_t start) {
  enum { N = 6 }; static GLuint q[N][2]; static uint8_t live[N]; static int at; static float last = -1;
  if (!es_timed()) return -1;
  if (!q[0][0]) glGenQueries(N * 2, &q[0][0]);
  if (start) {
    at = (at + 1) % N; GLuint done = 0;
    if (live[at]) { glGetQueryObjectuiv(q[at][1], GL_QUERY_RESULT_AVAILABLE, &done); if (done) { GLuint64 a, b; glGetQueryObjectui64v(q[at][0], GL_QUERY_RESULT, &a); glGetQueryObjectui64v(q[at][1], GL_QUERY_RESULT, &b); last = (float)(b - a) / 1e6f; } }
    glQueryCounter(q[at][0], GL_TIMESTAMP); live[at] = 0;
  } else { glQueryCounter(q[at][1], GL_TIMESTAMP); live[at] = 1; }
  return last;
}
// How long the GPU takes over whole frames, for the automatic scale (game/pace.blood), without ever waiting for an answer.
// Apple's OpenGL has queries too, but what they say on a chip that draws tile by tile is not to be trusted, and asking may
// stall. There a frame is timed by waiting for it, and only when `ask` says so. BLOODCRAFT_CLOCK=0 or 1 decides by hand.
static float took_ms[9]; static int took_n, took_at, era; static float by_wait; static double t_from; static int hand;
static double now_ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec * 1e3 + (double)t.tv_nsec / 1e6; }
int32_t hg_chip_clock(void) {
  static int is = -1; if (is >= 0) return is;
  const char *e = getenv("BLOODCRAFT_CLOCK"); is = hg_clocked();
#if WEB
  is = 1;
#elif defined(__APPLE__) && !PHONE
  is = 0;
#endif
  if (e) is = atoi(e) && es_timed(); return is;
}
#if WEB
// Chrome has a clock for the chip, as an extension of its own. Without it nothing is measured, and frames that come late have to do.
#include <emscripten.h>
EM_JS(void, clock_begins, (void), {
  const g = GLctx, c = Module.chip ??= { x: g.getExtension("EXT_disjoint_timer_query_webgl2"), live: [], now: null };
  if (c.x && !c.now && c.live.length < 6) g.beginQuery(c.x.TIME_ELAPSED_EXT, c.now = g.createQuery());
});
EM_JS(void, clock_ends, (int era), { const c = Module.chip; if (!c || !c.now) return; GLctx.endQuery(c.x.TIME_ELAPSED_EXT); c.live.push([c.now, era]); c.now = null; });
EM_JS(double, clock_says, (int era), {
  const g = GLctx, c = Module.chip; if (!c || !c.live.length || !g.getQueryParameter(c.live[0][0], g.QUERY_RESULT_AVAILABLE)) return -1;
  const [q, of] = c.live.shift(), v = g.getQueryParameter(q, g.QUERY_RESULT) / 1e6; g.deleteQuery(q); return of === era && !g.getParameter(c.x.GPU_DISJOINT_EXT) ? v : 0;
});
void hg_chip_start(int32_t ask) {
  (void)ask; double v; while ((v = clock_says(era)) >= 0) if (v > 0) { took_ms[took_at++ % 9] = (float)v; if (took_n < 9) took_n++; }
  clock_begins();
}
void hg_chip_end(void) { clock_ends(era); }
#else
enum { CHIPS = 6 };
static GLuint cq[CHIPS][2]; static int c_era[CHIPS], c_at; static uint8_t c_live[CHIPS];
void hg_chip_start(int32_t ask) {
  hand = 0;
  if (!hg_chip_clock()) { if (ask) { glFinish(); hand = 1; t_from = now_ms(); } return; }
  if (!cq[0][0]) glGenQueries(CHIPS * 2, &cq[0][0]);
  for (int i = 0; i < CHIPS; i++) if (c_live[i]) {
    GLuint done = 0; glGetQueryObjectuiv(cq[i][1], GL_QUERY_RESULT_AVAILABLE, &done); if (!done) continue;
    GLuint64 a = 0, b = 0; glGetQueryObjectui64v(cq[i][0], GL_QUERY_RESULT, &a); glGetQueryObjectui64v(cq[i][1], GL_QUERY_RESULT, &b); c_live[i] = 0;
    if (c_era[i] == era && b > a) { took_ms[took_at++ % 9] = (float)(b - a) / 1e6f; if (took_n < 9) took_n++; }
  }
  c_at = (c_at + 1) % CHIPS; if (c_live[c_at]) { hand = -1; return; } // all still under way: this frame goes untimed
  c_era[c_at] = era; glQueryCounter(cq[c_at][0], GL_TIMESTAMP);
}
void hg_chip_end(void) {
  if (hg_chip_clock()) { if (!hand && cq[0][0]) { glQueryCounter(cq[c_at][1], GL_TIMESTAMP); c_live[c_at] = 1; } return; }
  if (hand != 1) return;
  // The chip may have begun while the calls were still being made, so a third of that time counts as its own. Who waits for it
  // only briefly was the slower one, however long that took.
  double mid = now_ms(), mine = mid - t_from; glFinish(); double wait = now_ms() - mid; by_wait = (float)(wait + (mine * 0.33 < wait * 0.5 ? mine * 0.33 : wait * 0.5)); hand = 0;
}
#endif
// Forgets what was measured: the picture has another size now.
void hg_chip_anew(void) { took_n = took_at = 0; era++; by_wait = 0; }
// Milliseconds: the middle one of the last nine frames, or the one frame timed by waiting, which is told once. 0 for not known.
float hg_chip(void) {
  if (!hg_chip_clock()) { float v = by_wait; by_wait = 0; return v; }
  if (took_n < 5) return 0;
  float v[9]; memcpy(v, took_ms, sizeof(float) * (size_t)took_n); qsort(v, (size_t)took_n, sizeof *v, by); return v[took_n / 2];
}
// Milliseconds of work this thread has done, however busy the machine is with others.
#if WEB
double hg_worked(void) { return now_ms() - hw_waited; }
#else
double hg_worked(void) { struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return (double)t.tv_sec * 1e3 + (double)t.tv_nsec / 1e6; }
#endif
