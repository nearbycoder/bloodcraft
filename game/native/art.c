// Painting textures on the graphics card. Set 0 is block art (color and relief), set 1 item pictures.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gl.h"

// Relief, item pictures and the book stay bound; two are for work. The list is in gfx.c.
extern const int32_t hg_at_relief, hg_at_icons, hg_at_book, hg_at_paint, hg_at_work;
static struct { GLuint tex[2]; int size, layers, levels; } set[2];
static GLuint fb, photo, blank_va; static GLint port[4]; static int busy;
static GLint back; static GLboolean srgb;

static void bind_all(void) {
  glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D_ARRAY, set[0].tex[0]);
  glActiveTexture(GL_TEXTURE0 + hg_at_relief); glBindTexture(GL_TEXTURE_2D_ARRAY, set[0].tex[1]);
  glActiveTexture(GL_TEXTURE0 + hg_at_icons); glBindTexture(GL_TEXTURE_2D_ARRAY, set[1].tex[0]);
}
static void attach(int s, int layer, int level) {
  int w = set[s].size >> level; if (w < 1) w = 1;
  for (int k = 0; k < 2; k++) if (set[s].tex[k]) glFramebufferTextureLayer(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + k, set[s].tex[k], level, layer);
  glViewport(0, 0, w, w);
}
// One array of square textures with all its smaller copies, or 0 when the card refuses.
static GLuint array_of(int s, int k, int size, int layers, int levels) {
  GLuint t = 0; while (glGetError()) {}
  glGenTextures(1, &t); glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D_ARRAY, t);
  for (int l = 0; l < levels; l++) { int w = size >> l; glTexImage3D(GL_TEXTURE_2D_ARRAY, l, k ? GL_RGBA8 : GL_SRGB8_ALPHA8, w, w, layers, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL); }
  GLfloat an = 0; glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &an); if (an > 16) an = 16;
  // Where the processor draws, looking along a surface costs a picture seconds: Mesa 23 took 26 s for one of 320x200.
  const char *who = (const char *)glGetString(GL_RENDERER); static const char *slow[] = {"llvmpipe", "softpipe", "SwiftShader", "Software", "Basic Render"};
  for (int i = 0; who && i < 5; i++) if (strstr(who, slow[i])) an = 1;
  if (an >= 1) glTexParameterf(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_ANISOTROPY_EXT, k ? (an > 4 ? 4 : an) : an);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_LEVEL, levels - 1);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  if (s) { glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE); }
  if (glGetError()) { glDeleteTextures(1, &t); return 0; }
  return t;
}
static int most_layers(void) {
  static GLint most; if (!most) { glGetIntegerv(GL_MAX_ARRAY_TEXTURE_LAYERS, &most); const char *w = getenv("BLOODCRAFT_LAYERS"); if (w && atoi(w) > 1 && atoi(w) < most) most = atoi(w); } // fewer, to test a full card
  return most;
}
// Makes room for `layers` square textures. Returns how many fit, or 0 when the card refuses.
int32_t ha_open(int32_t s, int32_t size, int32_t layers) {
  if (s < 0 || s > 1 || size < 16 || size > 1024 || layers < 1) return 0;
  if (layers > most_layers()) layers = most_layers();
  int levels = 1; while (size >> levels) levels++;
  for (int k = 0; k < (s ? 1 : 2); k++) {
    if (set[s].tex[k]) glDeleteTextures(1, &set[s].tex[k]);
    if (!(set[s].tex[k] = array_of(s, k, size, layers, levels))) { set[s].size = 0; return 0; }
  }
  set[s].size = size; set[s].layers = layers; set[s].levels = levels; return layers;
}
// More layers, with everything on the old ones kept. Returns how many there are now.
int32_t ha_grow(int32_t s, int32_t layers) {
  if (s < 0 || s > 1 || !set[s].size) return 0;
  if (layers > most_layers()) layers = most_layers(); if (layers <= set[s].layers) return set[s].layers;
  GLuint now[2] = {0, 0}; int kinds = s ? 1 : 2;
  for (int k = 0; k < kinds; k++) if (!(now[k] = array_of(s, k, set[s].size, layers, set[s].levels))) { for (int j = 0; j < k; j++) glDeleteTextures(1, &now[j]); return set[s].layers; }
  GLint was = 0; PFNGLCOPYIMAGESUBDATAPROC copy = es_level() >= 43 ? (PFNGLCOPYIMAGESUBDATAPROC)SDL_GL_GetProcAddress("glCopyImageSubData") : NULL;
  static GLuint two[2]; if (!copy) { glGetIntegerv(GL_FRAMEBUFFER_BINDING, &was); if (!two[0]) glGenFramebuffers(2, two); glBindFramebuffer(GL_READ_FRAMEBUFFER, two[0]); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, two[1]); glDisable(GL_FRAMEBUFFER_SRGB); }
  for (int k = 0; k < kinds; k++) {
    for (int l = 0; l < set[s].levels; l++) {
      int w = set[s].size >> l;
      if (copy) { copy(set[s].tex[k], GL_TEXTURE_2D_ARRAY, l, 0, 0, 0, now[k], GL_TEXTURE_2D_ARRAY, l, 0, 0, 0, w, w, set[s].layers); continue; }
      for (int i = 0; i < set[s].layers; i++) { glFramebufferTextureLayer(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, set[s].tex[k], l, i); glFramebufferTextureLayer(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, now[k], l, i); glBlitFramebuffer(0, 0, w, w, 0, 0, w, w, GL_COLOR_BUFFER_BIT, GL_NEAREST); }
    }
    glDeleteTextures(1, &set[s].tex[k]); set[s].tex[k] = now[k];
  }
  if (!copy) { glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)was); glEnable(GL_FRAMEBUFFER_SRGB); }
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
  GLenum two[2] = {GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1}; glDrawBuffers(s ? 1 : 2, two);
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
void ha_draw(int32_t s, uint32_t prog, uint32_t fit, int32_t layer, int32_t seed, int32_t stand) {
  static GLuint wfb, wtex[2]; static int wsize;
  if (layer < 0 || layer >= set[s].layers || !(fit = hg_there(fit))) return; // hg_use sees to `prog`, but nobody to this one
  int n = set[s].size * 2;
  if (wsize != n) {
    if (!wfb) { glGenFramebuffers(1, &wfb); glGenTextures(2, wtex); }
    glBindFramebuffer(GL_FRAMEBUFFER, wfb); wsize = n;
    for (int k = 0; k < 2; k++) {
      glActiveTexture(GL_TEXTURE0 + (k ? hg_at_work : hg_at_paint)); glBindTexture(GL_TEXTURE_2D, wtex[k]);
      glTexImage2D(GL_TEXTURE_2D, 0, k ? es_float(GL_RGBA32F) : GL_RGBA16F, n, n, 0, GL_RGBA, GL_FLOAT, NULL);
      glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
      glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0 + k, GL_TEXTURE_2D, wtex[k], 0);
    }
    GLenum two[2] = {GL_COLOR_ATTACHMENT0, GL_COLOR_ATTACHMENT1}; glDrawBuffers(2, two);
  }
  glBindFramebuffer(GL_FRAMEBUFFER, wfb); glViewport(0, 0, n, n);
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindTexture(GL_TEXTURE_2D, 0); glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D, photo);
  glUniform1i(glGetUniformLocation(prog, "photo"), hg_at_paint); glUniform1i(glGetUniformLocation(prog, "one"), 1); glUniform3i(glGetUniformLocation(prog, "what"), seed, stand, set[s].size); first(prog, 0); glDrawArrays(GL_TRIANGLES, 0, 3); first(prog, 1);
  glUseProgram(fit); glBindFramebuffer(GL_FRAMEBUFFER, fb); attach(s, layer, 0);
  for (int k = 0; k < 2; k++) { glActiveTexture(GL_TEXTURE0 + (k ? hg_at_work : hg_at_paint)); glBindTexture(GL_TEXTURE_2D, wtex[k]); }
  glUniform1i(glGetUniformLocation(fit, "color"), hg_at_paint); glUniform1i(glGetUniformLocation(fit, "form"), hg_at_work); glDrawArrays(GL_TRIANGLES, 0, 3);
}
// A picture from a texture pack, for the painter's `photo`.
void ha_photo(int32_t w, int32_t h, const uint8_t *d, size_t n) {
  if (w < 1 || h < 1 || n < (size_t)w * h * 4) return;
  if (!photo) glGenTextures(1, &photo);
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
  GLint at = glGetUniformLocation(prog, "layer"); glUniform1i(glGetUniformLocation(prog, "above"), hg_at_paint); glUniform1i(glGetUniformLocation(prog, "above2"), hg_at_work);
  for (int l = 1; l < set[s].levels; l++) { range(s, l - 1, l - 1); for (size_t i = 0; i < n; i++) if ((int)list[i] < set[s].layers) { attach(s, (int)list[i], l); glUniform1i(at, (int)list[i]); glDrawArrays(GL_TRIANGLES, 0, 3); } }
  range(s, 0, set[s].levels - 1);
}
// Leaves things as ha_begin found them: pictures are painted in the middle of a frame too.
void ha_end(void) { if (!busy) return; busy = 0; if (!srgb) glDisable(GL_FRAMEBUFFER_SRGB); glDepthMask(1); glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)back); glViewport(port[0], port[1], port[2], port[3]); bind_all(); }
// A finished picture as it lies on the card: `k` 0 is color, 1 relief; `level` counts halvings.
int32_t ha_take(int32_t k, int32_t layer, int32_t level, uint8_t *d, size_t n) {
  int w = set[0].size >> level; if (layer < 0 || layer >= set[0].layers || w < 1 || n < (size_t)w * w * 4) return 0;
  GLuint f; GLint was; glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &was); glGenFramebuffers(1, &f); glBindFramebuffer(GL_READ_FRAMEBUFFER, f);
  glFramebufferTextureLayer(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, set[0].tex[k ? 1 : 0], level, layer); glReadBuffer(GL_COLOR_ATTACHMENT0);
  glReadPixels(0, 0, w, w, GL_RGBA, GL_UNSIGNED_BYTE, d); glBindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)was); glDeleteFramebuffers(1, &f); return w;
}
