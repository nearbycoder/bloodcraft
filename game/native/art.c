// Painting textures on the graphics card. Set 0 is block art (color and relief), set 1 item pictures.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gl.h"

// Relief, item pictures and the book stay bound; two are for work. The list is in gfx.c.
extern const int32_t hg_at_relief, hg_at_icons, hg_at_book, hg_at_paint, hg_at_work;
static struct { GLuint tex[2]; int size, layers, levels; } set[3]; // the third is only for looking whether painting works, see below
#define KINDS(s) ((s) == 1 ? 1 : 2)
static GLuint fb, photo, blank_va; static GLint port[4]; static int busy;
static GLint back; static GLboolean srgb;

// How the pictures get onto their layers. 0 is the plain way; the others are for chips that get it wrong, found out at the start by
// ha_check: SMALL makes the smaller copies on the processor, FLAT paints into a flat picture first and hands that on, ONE draws into one
// picture at a time, PLAIN works without floats, COLORS doesn't draw at all and mixes a picture from its two colors.
enum { SMALL = 1, FLAT = 2, ONE = 4, PLAIN = 8, COLORS = 16 };
static int way;
// For trying them: what BLOODCRAFT_SPOIL names comes out empty.
static void spoil(const char *what) { if (hg_es && es_spoilt(what)) { glClearColor(0, 0, 0, 0); glClear(GL_COLOR_BUFFER_BIT); } }
static void into(int k) { GLenum b[2] = {k == 1 ? GL_NONE : GL_COLOR_ATTACHMENT0, k == 0 ? GL_NONE : GL_COLOR_ATTACHMENT1}; glDrawBuffers(2, b); } // the first, the second or both
static void sweep(int kinds) {
  if (kinds < 2 || !(way & ONE)) { glDrawArrays(GL_TRIANGLES, 0, 3); if (kinds > 1) spoil("two"); return; }
  for (int k = 0; k < 2; k++) { into(k); glDrawArrays(GL_TRIANGLES, 0, 3); }
  into(2);
}

static void bind_all(void) {
  glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D_ARRAY, set[0].tex[0]);
  glActiveTexture(GL_TEXTURE0 + hg_at_relief); glBindTexture(GL_TEXTURE_2D_ARRAY, set[0].tex[1]);
  glActiveTexture(GL_TEXTURE0 + hg_at_icons); glBindTexture(GL_TEXTURE_2D_ARRAY, set[1].tex[0]);
}
static void attach(int s, int layer, int level) {
  int w = set[s].size >> level; if (w < 1) w = 1;
  for (int k = 0; k < 2; k++) if (set[s].tex[k]) glFramebufferTextureLayer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + k, set[s].tex[k], level, hg_es && es_spoilt("layer") ? 0 : layer);
  glViewport(0, 0, w, w);
}
// One array of square textures with all its smaller copies, or 0 when the card refuses.
static GLuint array_of(int s, int k, int size, int layers, int levels) {
  GLuint t = 0; while (glGetError()) {}
  glGenTextures(1, &t); glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D_ARRAY, t);
#ifdef __EMSCRIPTEN__
  // A browser lets nobody draw into a smaller copy unless the texture's room is fixed; the processor would have to make them all.
  glTexStorage3D(GL_TEXTURE_2D_ARRAY, levels, k ? GL_RGBA8 : GL_SRGB8_ALPHA8, size, size, layers);
#else
  for (int l = 0; l < levels; l++) { int w = size >> l; glTexImage3D(GL_TEXTURE_2D_ARRAY, l, k ? GL_RGBA8 : GL_SRGB8_ALPHA8, w, w, layers, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL); }
#endif
  GLfloat an = 0; glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &an); if (an > 16) an = 16;
  // Where the processor draws, looking along a surface costs a picture seconds: Mesa 23 took 26 s for one of 320x200.
  const char *who = (const char *)glGetString(GL_RENDERER); static const char *slow[] = {"llvmpipe", "softpipe", "SwiftShader", "Software", "Basic Render"};
  for (int i = 0; who && i < 5; i++) if (strstr(who, slow[i])) an = 1;
  if (an >= 1) glTexParameterf(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_ANISOTROPY_EXT, k ? (an > 4 ? 4 : an) : an);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_LEVEL, levels - 1);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  if (s == 1) { glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE); }
  if (glGetError()) { glDeleteTextures(1, &t); return 0; }
  return t;
}
static int most_layers(void) {
  static GLint most; if (!most) { glGetIntegerv(GL_MAX_ARRAY_TEXTURE_LAYERS, &most); const char *w = getenv("BLOODCRAFT_LAYERS"); if (w && atoi(w) > 1 && atoi(w) < most) most = atoi(w); } // fewer, to test a full card
  return most;
}
// The surface painted on keeps nothing that is about to go. Android's emulator frees a texture that is still attached, looks at that
// surface with every glReadPixels, whichever is read from, and then refuses or, once in a dozen starts, falls over.
static void let_go(void) {
  if (!fb) return;
  GLint was; glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &was); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, fb);
  for (int k = 0; k < 2; k++) glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + k, GL_TEXTURE_2D, 0, 0);
  glBindFramebuffer(GL_DRAW_FRAMEBUFFER, (GLuint)was);
}
// Makes room for `layers` square textures. Returns how many fit, or 0 when the card refuses.
int32_t ha_open(int32_t s, int32_t size, int32_t layers) {
  if (s < 0 || s > 2 || size < 16 || size > 1024 || layers < 1) return 0;
  if (layers > most_layers()) layers = most_layers();
  int levels = 1; while (size >> levels) levels++;
  let_go();
  for (int k = 0; k < KINDS(s); k++) {
    if (set[s].tex[k]) glDeleteTextures(1, &set[s].tex[k]);
    if (!(set[s].tex[k] = array_of(s, k, size, layers, levels))) { set[s].size = 0; return 0; }
  }
  set[s].size = size; set[s].layers = layers; set[s].levels = levels; return layers;
}
// More layers, with everything on the old ones kept. Returns how many there are now.
int32_t ha_grow(int32_t s, int32_t layers) {
  if (s < 0 || s > 2 || !set[s].size) return 0;
  if (layers > most_layers()) layers = most_layers(); if (layers <= set[s].layers) return set[s].layers;
  GLuint now[2] = {0, 0}; int kinds = KINDS(s);
  for (int k = 0; k < kinds; k++) if (!(now[k] = array_of(s, k, set[s].size, layers, set[s].levels))) { for (int j = 0; j < k; j++) glDeleteTextures(1, &now[j]); return set[s].layers; }
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); let_go();
  for (int k = 0; k < kinds; k++) {
    for (int l = 0; l < set[s].levels; l++) es_layers(set[s].tex[k], now[k], set[s].layers, l, set[s].size >> l, k ? GL_RGBA8 : GL_SRGB8_ALPHA8);
    glDeleteTextures(1, &set[s].tex[k]); set[s].tex[k] = now[k];
  }
  set[s].layers = layers; bind_all(); return layers;
}
// The book: for each picture, the layer it lies on. One word each, 256 to a row.
void ha_book(const uint32_t *d, size_t n) {
  static GLuint t; if (n < 65536) return;
  glActiveTexture(GL_TEXTURE0 + hg_at_book);
  if (!t) { glGenTextures(1, &t); glBindTexture(GL_TEXTURE_2D, t); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, 0); }
  glBindTexture(GL_TEXTURE_2D, t); glTexImage2D(GL_TEXTURE_2D, 0, GL_R32UI, 256, 256, 0, GL_RED_INTEGER, GL_UNSIGNED_INT, d);
}
// Starts a round of painting: the program in use draws into set `s`.
void ha_begin(int32_t s) {
  if (!busy) { busy = 1; glGetIntegerv(GL_VIEWPORT, port); glGetIntegerv(GL_FRAMEBUFFER_BINDING, &back); srgb = glIsEnabled(GL_FRAMEBUFFER_SRGB); }
  if (!fb) glGenFramebuffers(1, &fb); if (!blank_va) glGenVertexArrays(1, &blank_va);
  glBindFramebuffer(GL_FRAMEBUFFER, fb);
  glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT1, GL_TEXTURE_2D, 0, 0); attach(s, 0, 0);
  GLenum two[2] = {GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1}; glDrawBuffers(KINDS(s), two);
  glDisable(GL_DEPTH_TEST); glDisable(GL_BLEND); glDisable(GL_CULL_FACE); glDepthMask(0); glEnable(GL_FRAMEBUFFER_SRGB); glBindVertexArray(blank_va);
}
// The painter in use draws at twice the size into a work target; `fit` then averages it into the layer.
// How long the painter's programs take to get ready, most of which passes when each is first used. Only trial builds ask.
int ha_firsts, ha_first_ms;
static void first(GLuint prog, int done) {
  static uint8_t seen[1 << 15]; static int on = -1; static Uint64 t;
  if (on < 0) on = SDL_getenv("BLOODCRAFT_TRIAL") != NULL;
  if (!on || prog >= sizeof seen * 8 || (seen[prog >> 3] >> (prog & 7) & 1)) return;
  glFinish(); if (!done) { t = SDL_GetTicks(); return; }
  int ms = (int)(SDL_GetTicks() - t); seen[prog >> 3] |= (uint8_t)(1 << (prog & 7)); ha_firsts++; ha_first_ms += ms;
  if (ms > 500) fprintf(stderr, "paint: program %u took %d ms\n", prog, ms);
}
uint32_t hg_there(uint32_t p); // in programs.c

// ---- the ways round ----
static GLuint ffb, flat[2]; static int flat_size; // FLAT
static uint8_t *last; static int last_w; // COLORS: the latest photo
static void put(int s, int k, int layer, int level, int w, const uint8_t *px) {
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D_ARRAY, set[s].tex[k]); glTexSubImage3D(GL_TEXTURE_2D_ARRAY, level, 0, 0, layer, w, w, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
}
static void flatly(int s) {
  int w = set[s].size; if (!ffb) { glGenFramebuffers(1, &ffb); glGenTextures(2, flat); }
  glBindFramebuffer(GL_FRAMEBUFFER, ffb);
  for (int k = 0; flat_size != w && k < 2; k++) {
    glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D, flat[k]); glTexImage2D(GL_TEXTURE_2D, 0, k ? GL_RGBA8 : GL_SRGB8_ALPHA8, w, w, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, 0); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + k, GL_TEXTURE_2D, flat[k], 0);
  }
  flat_size = w; into(2); glViewport(0, 0, w, w);
}
static void handed_on(int s, int layer) {
  int w = set[s].size; uint8_t *px = malloc((size_t)w * w * 4); if (!px) return;
  for (int k = 0; k < KINDS(s); k++) { glReadBuffer(GL_COLOR_ATTACHMENT0 + k); glReadPixels(0, 0, w, w, GL_RGBA, GL_UNSIGNED_BYTE, px); put(s, k, layer, 0, w, px); }
  free(px);
}
// Reads a layer back. Its surface is bound for drawing as well: see let_go.
static int read_layer(GLuint t, int level, int layer, int w, uint8_t *d) {
  GLuint f; GLint r, o; glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &r); glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &o); glGenFramebuffers(1, &f); glBindFramebuffer(GL_FRAMEBUFFER, f);
  glFramebufferTextureLayer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, t, level, layer); glReadBuffer(GL_COLOR_ATTACHMENT0); glReadPixels(0, 0, w, w, GL_RGBA, GL_UNSIGNED_BYTE, d);
  glBindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)r); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, (GLuint)o); glDeleteFramebuffers(1, &f); return w;
}
// SMALL: as ART_MIP does it, only simpler. Color is weighed by cover, and thin things keep their body.
static void smaller(int s, int layer) {
  uint8_t *px = malloc((size_t)set[s].size * set[s].size * 4); if (!px) return;
  for (int k = 0; k < KINDS(s); k++) for (int l = 1, w = read_layer(set[s].tex[k], 0, layer, set[s].size, px) / 2; l < set[s].levels; l++, w /= 2) {
    for (int y = 0; y < w; y++) for (int x = 0; x < w; x++) {
      int sum[4] = {0}, bare[4] = {0}, all = 0, top = 0;
      for (int i = 0; i < 4; i++) { const uint8_t *q = px + ((y * 2 + (i >> 1)) * w * 2 + x * 2 + (i & 1)) * 4; int c = k ? 1 : q[3]; all += c; if (q[3] > top) top = q[3]; for (int j = 0; j < 4; j++) { sum[j] += q[j] * c; bare[j] += q[j]; } }
      uint8_t *o = px + (y * w + x) * 4; for (int j = 0; j < 4; j++) o[j] = (uint8_t)(k || !all ? bare[j] / 4 : sum[j] / all);
      if (!k) o[3] = (uint8_t)((all / 4 * 62 + top * 38) / 100);
    }
    put(s, k, layer, l, w, px);
  }
  free(px);
}
// COLORS: a photo as it is; else grains between the two colors, stalks for what stands up by itself and a disk for an item.
static uint32_t hue[2]; static int from_photo;
void ha_hues(uint32_t base, uint32_t accent) { hue[0] = base; hue[1] = accent; } // what the next picture is made of, for this
static void colors(int s, int layer, int seed, int stand) {
  int w = set[s].size; uint8_t *px = malloc((size_t)w * w * 4); if (!px) return;
  uint8_t a[3], b[3]; for (int j = 0; j < 3; j++) { a[j] = (uint8_t)(hue[0] >> (16 - j * 8)); b[j] = (uint8_t)(hue[1] >> (16 - j * 8)); }
  int photo_ = last && from_photo; from_photo = 0;
  for (int y = 0; y < w; y++) for (int x = 0; x < w; x++) {
    uint8_t *o = px + (y * w + x) * 4; uint32_t h = (uint32_t)(x * 32 / w * 374761 + y * 32 / w * 668265 + seed) * 2654435761u; h ^= h >> 15; h *= 2246822519u; h ^= h >> 13; float t = (float)(h >> 24) / 512.0f, u = (float)x / (float)w - 0.5f, v = (float)y / (float)w - 0.5f;
    if (photo_) { const uint8_t *q = last + (y * last_w / w * last_w + x * last_w / w) * 4; memcpy(o, q, 3); o[3] = q[3] < 102 ? 0 : 128; continue; }
    for (int j = 0; j < 3; j++) o[j] = (uint8_t)((float)a[j] + (float)(b[j] - a[j]) * t);
    o[3] = s == 1 ? (u * u + v * v < 0.16f ? 128 : 0) : stand == 1 ? ((x * 16 / w) % 3 == 1 ? 128 : 0) : 128;
  }
  put(s, 0, layer, 0, w, px);
  if (KINDS(s) > 1) { for (int i = 0; i < w * w; i++) { const uint8_t r[4] = {128, 128, 204, 0}; memcpy(px + i * 4, r, 4); } put(s, 1, layer, 0, w, px); }
  free(px);
}
void ha_draw(int32_t s, uint32_t prog, uint32_t fit, int32_t layer, int32_t seed, int32_t stand) {
  static GLuint wfb, wtex[2]; static int wsize, plain;
  if (layer < 0 || layer >= set[s].layers) return;
  // hg_use sees to `prog`, but nobody to `fit`. Where the card won't have one of them, a plain picture is better than none.
  if ((way & COLORS) || !hg_there(prog) || !(fit = hg_there(fit))) { colors(s, layer, seed, stand); return; }
  int n = set[s].size * 2;
  if (wsize != n || plain != (way & PLAIN)) {
    plain = way & PLAIN;
    if (!wfb) { glGenFramebuffers(1, &wfb); glGenTextures(2, wtex); }
    glBindFramebuffer(GL_FRAMEBUFFER, wfb); wsize = n;
    for (int k = 0; k < 2; k++) {
      glActiveTexture(GL_TEXTURE0 + (k ? hg_at_work : hg_at_paint)); glBindTexture(GL_TEXTURE_2D, wtex[k]);
      if (plain) glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, n, n, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL); else glTexImage2D(GL_TEXTURE_2D, 0, k ? es_float(GL_RGBA32F) : GL_RGBA16F, n, n, 0, GL_RGBA, GL_FLOAT, NULL);
      glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
      glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + k, GL_TEXTURE_2D, wtex[k], 0);
    }
    GLenum two[2] = {GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1}; glDrawBuffers(2, two);
  }
  glBindFramebuffer(GL_FRAMEBUFFER, wfb); glViewport(0, 0, n, n);
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindTexture(GL_TEXTURE_2D, 0); glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D, photo);
  glUniform1i(glGetUniformLocation(prog, "photo"), hg_at_paint); glUniform1i(glGetUniformLocation(prog, "one"), 1); glUniform3i(glGetUniformLocation(prog, "what"), seed, stand, set[s].size); first(prog, 0); sweep(2); if (!plain) spoil("float"); first(prog, 1);
  glUseProgram(fit); if (way & FLAT) flatly(s); else { glBindFramebuffer(GL_FRAMEBUFFER, fb); attach(s, layer, 0); }
  for (int k = 0; k < 2; k++) { glActiveTexture(GL_TEXTURE0 + (k ? hg_at_work : hg_at_paint)); glBindTexture(GL_TEXTURE_2D, wtex[k]); }
  glUniform1i(glGetUniformLocation(fit, "color"), hg_at_paint); glUniform1i(glGetUniformLocation(fit, "form"), hg_at_work); sweep(KINDS(s)); spoil("draw"); from_photo = 0;
  if (way & FLAT) { handed_on(s, layer); glBindFramebuffer(GL_FRAMEBUFFER, fb); }
}
// A picture from a texture pack, for the painter's `photo`.
void ha_photo(int32_t w, int32_t h, const uint8_t *d, size_t n) {
  if (w < 1 || h < 1 || n < (size_t)w * h * 4) return;
  if (!photo) glGenTextures(1, &photo);
  from_photo = hg_es; if (hg_es) { free(last); last = malloc((size_t)w * h * 4); last_w = w; if (last) memcpy(last, d, (size_t)w * h * 4); }
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D, photo); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, d);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
}
// Relief a texture pack drew itself, in place of what `photo` guessed from light and dark.
void ha_relief(int32_t layer, const uint8_t *d, size_t n) {
  int w = set[0].size; if (layer < 0 || layer >= set[0].layers || n < (size_t)w * w * 4) return;
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D_ARRAY, set[0].tex[1]); glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, 0, 0, layer, w, w, 1, GL_RGBA, GL_UNSIGNED_BYTE, d);
}
static void range(int s, int lo, int hi) {
  for (int k = 0; k < 2; k++) if (set[s].tex[k]) {
    glActiveTexture(GL_TEXTURE0 + (k ? hg_at_work : hg_at_paint)); glBindTexture(GL_TEXTURE_2D_ARRAY, set[s].tex[k]); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_BASE_LEVEL, lo); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_LEVEL, hi);
  }
}
// Smaller copies of the listed layers, made by the program in use.
void ha_mips(int32_t s, uint32_t prog, const uint32_t *list, size_t n) {
  if ((way & SMALL) || !hg_there(prog)) { for (size_t i = 0; i < n; i++) if ((int)list[i] < set[s].layers) smaller(s, (int)list[i]); return; }
  GLint at = glGetUniformLocation(prog, "layer"); glUniform1i(glGetUniformLocation(prog, "above"), hg_at_paint); glUniform1i(glGetUniformLocation(prog, "above2"), hg_at_work);
  for (int l = 1; l < set[s].levels; l++) { range(s, l - 1, l - 1); for (size_t i = 0; i < n; i++) if ((int)list[i] < set[s].layers) { attach(s, (int)list[i], l); glUniform1i(at, (int)list[i]); sweep(KINDS(s)); spoil("mips"); } }
  range(s, 0, set[s].levels - 1);
}
// Leaves things as ha_begin found them: pictures are painted in the middle of a frame too.
void ha_end(void) { if (!busy) return; busy = 0; if (!srgb) glDisable(GL_FRAMEBUFFER_SRGB); glDepthMask(1); glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)back); glViewport(port[0], port[1], port[2], port[3]); bind_all(); }
// A finished picture as it lies on the card: `k` 0 is color, 1 relief; `level` counts halvings.
int32_t ha_take(int32_t k, int32_t layer, int32_t level, uint8_t *d, size_t n) {
  int w = set[0].size >> level; if (layer < 0 || layer >= set[0].layers || w < 1 || n < (size_t)w * w * 4) return 0;
  return read_layer(set[0].tex[k ? 1 : 0], level, layer, w, d);
}

// ---- whether painting works here ----
// Some chips do something else than they are told and say nothing. So on ES a picture of four colors is painted at the start as the game
// paints, made smaller, moved to a larger array, and read back each time. What comes out wrong is done another way from then on. This takes
// a moment and a set number of tries, whatever it finds. A file that is there only meanwhile tells a start that ended in the middle of
// it; after two of those the game takes the most careful way and looks no more.
static const uint8_t four[4][4] = {{200, 60, 40, 255}, {40, 180, 70, 255}, {60, 90, 210, 255}, {220, 200, 50, 0}};
static uint8_t *room;
// Whether layer `i` holds the picture that was turned `turn` times. Says so with the colors it found.
static int right(const char *what, int i, int level, int turn) {
  int bad = 0; char l[300]; size_t n = 0; l[0] = 0;
  for (int k = 0; k < 2; k++) {
    int w = read_layer(set[2].tex[k], level, i, set[2].size >> level, room);
    for (int q = 0; q < (k ? 1 : 4); q++) {
      const uint8_t *g = room + (((q >> 1) * 2 + 1) * w / 4 * w + ((q & 1) * 2 + 1) * w / 4) * 4, *e = four[(q + turn) & 3], relief[4] = {128, 128, 204, 0}; if (k) e = relief;
      for (int j = 0; j < 3; j++) if (abs(g[j] - e[j]) > (k ? 30 : 24) && (k || e[3])) bad |= 1 << k;
      if (!k && (e[3] ? g[3] < 100 : g[3] > 40)) bad |= 1;
      n += (size_t)SDL_snprintf(l + n, sizeof l - n, "%s%d,%d,%d,%d", k ? " / " : q ? " " : "", g[0], g[1], g[2], g[3]);
    }
  }
  GLenum e = glGetError(); es_note("painting:   %s, layer %d, level %d: %s (%s)%s", what, i, level, bad ? "WRONG" : "right", l, e ? ", refused" : ""); return !bad;
}
static void draw_four(uint32_t prog, uint32_t fit, int turn) {
  uint8_t px[4][4]; for (int q = 0; q < 4; q++) memcpy(px[q], four[(q + turn) & 3], 4);
  ha_photo(2, 2, px[0], sizeof px); glUseProgram(prog); ha_draw(2, prog, fit, turn, 13, 0);
}
int32_t ha_check(uint32_t prog, uint32_t fit, uint32_t mip, int32_t size) {
  static int done; if (done || !hg_es || es_spoilt("blind")) return way;
  done = 1; Uint64 t0 = SDL_GetTicks(); const char *mark = PHONE ? "drawing-check" : SDL_getenv("BLOODCRAFT_CHECK"); int left = 0;
  FILE *f = mark ? fopen(mark, "r") : NULL; if (f) { if (fscanf(f, "%d", &left) != 1) left = 0; fclose(f); }
  if (left >= 2) { way = FLAT | SMALL; es_way = 2; es_note("painting: the last checks never came to an end, so the most careful way is taken"); return way; }
  prog = hg_there(prog); mip = hg_there(mip); if (!prog || !mip || !hg_there(fit)) es_note("painting: the chip refuses a painter's shader");
  if (!(room = malloc((size_t)size * size * 4))) return way;
  if (mark && (f = fopen(mark, "w"))) { fprintf(f, "%d\n", left + 1); fclose(f); }
  while (glGetError()) {}
  static const int ways[] = {0, SMALL, FLAT, FLAT | SMALL, FLAT | ONE | SMALL, FLAT | PLAIN | SMALL, FLAT | ONE | PLAIN | SMALL, COLORS | SMALL}; int t = 0, good = 0, last_t = (int)(sizeof ways / sizeof *ways) - 1;
  const uint32_t two[2] = {0, 1};
  for (; t <= last_t && !good; t++) {
    way = ways[t]; if (!ha_open(2, size, 2)) { es_note("painting: no room to look"); way = 0; break; }
    es_note("painting: way %d", way); ha_begin(2); draw_four(prog, fit, 0); draw_four(prog, fit, 1);
    GLenum st = glCheckFramebufferStatus(GL_FRAMEBUFFER); if (st != GL_FRAMEBUFFER_COMPLETE) es_note("painting:   framebuffer %#x", st);
    int a = right("painted", 0, 0, 0), b = right("painted", 1, 0, 1); good = a && b;
    if (!good) { if (!(way & SMALL) && !(way & FLAT)) t++; continue; } // the smaller copies aren't what is wrong
    glUseProgram(mip); ha_mips(2, mip, two, 2); good = right("smaller", 1, 1, 1) & right("smaller", 0, 3, 0) & right("smaller", 1, set[2].levels - 3, 1);
  }
  if (!good) es_note("painting: nothing comes out right; going on with way %d", way);
  for (es_way = 0; set[2].size; es_way++) {
    ha_open(2, size, 2); ha_begin(2); draw_four(prog, fit, 0); draw_four(prog, fit, 1); glUseProgram(mip); ha_mips(2, mip, two, 2);
    ha_grow(2, 5); es_note("painting: moved by way %d", es_way); int a = right("moved", 0, 0, 0), b = right("moved", 1, 0, 1), c = right("moved", 1, 2, 1);
    if ((a && b && c) || es_way == 2 || !good) break;
  }
  let_go(); ha_end(); for (int k = 0; k < 2; k++) if (set[2].tex[k]) glDeleteTextures(1, &set[2].tex[k]);
  memset(&set[2], 0, sizeof set[2]); free(room); if (mark) remove(mark);
  es_note("painting: way %d, moving by way %d, looked at in %d ms", way, es_way, (int)(SDL_GetTicks() - t0)); return way;
}
