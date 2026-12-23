// Creatures: a buffer of numbers a frame that the shaders in game/herd_shaders.blood grow skins from.
#define GL_GLEXT_PROTOTYPES
#include <SDL3/SDL.h>
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

void hg_quads(size_t q); // in host.c: binds the shared index buffer, long enough for q quads

enum { ORDER = 5 };
extern const int32_t hg_at_herd; // the list of units is in gfx.c
static GLuint va, bones, view, lists, orders;
static uint32_t *held; static size_t many, cap; // the orders themselves, for where the card can't read them
static PFNGLMULTIDRAWELEMENTSINDIRECTPROC all;

// Which corners make up each kind of part. Sent once.
void hg_herd_lists(const uint32_t *c, size_t n) {
  if (va) return;
  glGenVertexArrays(1, &va); glGenBuffers(1, &bones); glGenBuffers(1, &lists); glGenBuffers(1, &orders); glGenTextures(1, &view);
  glBindVertexArray(va); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, lists); glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)(n * 4), c, GL_STATIC_DRAW);
  GLint a = 0, b = 0; glGetIntegerv(GL_MAJOR_VERSION, &a); glGetIntegerv(GL_MINOR_VERSION, &b);
  if (a * 10 + b >= 43) all = (PFNGLMULTIDRAWELEMENTSINDIRECTPROC)SDL_GL_GetProcAddress("glMultiDrawElementsIndirect");
}
// Makes room for this frame's numbers, then takes them piece by piece.
void hg_herd_begin(uint32_t n) {
  if (!va) return;
  glBindBuffer(GL_TEXTURE_BUFFER, bones); glBufferData(GL_TEXTURE_BUFFER, (GLsizeiptr)(n ? n : 4) * 4, NULL, GL_STREAM_DRAW);
  glActiveTexture(GL_TEXTURE0 + hg_at_herd); glBindTexture(GL_TEXTURE_BUFFER, view); glTexBuffer(GL_TEXTURE_BUFFER, GL_RGBA32F, bones);
}
void hg_herd_put(uint32_t at, const float *d, size_t n) { if (va && n) { glBindBuffer(GL_TEXTURE_BUFFER, bones); glBufferSubData(GL_TEXTURE_BUFFER, (GLintptr)at * 4, (GLsizeiptr)(n * 4), d); } }
void hg_herd_orders(const uint32_t *o, size_t n) {
  many = n / ORDER; if (!va || !many) return;
  if (all) { glBindBuffer(GL_DRAW_INDIRECT_BUFFER, orders); glBufferData(GL_DRAW_INDIRECT_BUFFER, (GLsizeiptr)(n * 4), o, GL_STREAM_DRAW); return; }
  if (n > cap) { cap = n * 2; held = realloc(held, cap * 4); }
  memcpy(held, o, n * 4);
}
// Draws the first n parts.
void hg_herd_skins(uint32_t n) {
  if (n > many) n = (uint32_t)many;
  if (!va || !n) return;
  glBindVertexArray(va); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, lists);
  if (all) { glBindBuffer(GL_DRAW_INDIRECT_BUFFER, orders); all(GL_TRIANGLES, GL_UNSIGNED_INT, 0, (GLsizei)n, 0); return; }
  for (const uint32_t *o = held; n; n--, o += ORDER) glDrawElementsBaseVertex(GL_TRIANGLES, (GLsizei)o[0], GL_UNSIGNED_INT, (const void *)((uintptr_t)o[2] * 4), (GLint)o[3]);
}
void hg_herd_quads(uint32_t n) { if (va && n) { glBindVertexArray(va); hg_quads(n); glDrawElements(GL_TRIANGLES, (GLsizei)n * 6, GL_UNSIGNED_INT, 0); } }
