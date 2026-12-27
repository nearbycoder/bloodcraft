// Particles live on the GPU: each is written once, when it is born, and the vertex shader works out
// where it is from its age. The buffer is a ring; game/particles.blood says what each word means.
#include <stddef.h>
#include <stdint.h>
#include "gl.h"

enum { ROOM = 65536, WORDS = 20 };
static GLuint va, vb;
static void ready(void) {
  if (va) return;
  glGenVertexArrays(1, &va); glGenBuffers(1, &vb); glBindVertexArray(va); glBindBuffer(GL_ARRAY_BUFFER, vb);
  glBufferData(GL_ARRAY_BUFFER, ROOM * WORDS * 4, NULL, GL_DYNAMIC_DRAW);
  for (GLuint i = 0; i < 5; i++) { glEnableVertexAttribArray(i); glVertexAttribDivisor(i, 1); }
}
void hg_parts_put(uint32_t at, const uint32_t *d, size_t n) {
  ready(); if (at >= ROOM || n / WORDS > ROOM - at) return;
  glBindBuffer(GL_ARRAY_BUFFER, vb); glBufferSubData(GL_ARRAY_BUFFER, (GLintptr)at * WORDS * 4, (GLsizeiptr)(n * 4), d);
}
void hg_parts_draw(uint32_t first, uint32_t count) {
  ready(); if (!count || first >= ROOM || count > ROOM - first) return;
  glBindVertexArray(va); glBindBuffer(GL_ARRAY_BUFFER, vb);
  for (GLuint i = 0; i < 5; i++) {
    const void *o = (const void *)((uintptr_t)first * WORDS * 4 + i * 16);
    if (i == 4) glVertexAttribIPointer(i, 4, GL_UNSIGNED_INT, WORDS * 4, o); else glVertexAttribPointer(i, 4, GL_FLOAT, GL_FALSE, WORDS * 4, o);
  }
  // Colors arrive already multiplied by coverage, so glowing and covering particles share one draw.
  glEnable(GL_BLEND); glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA); glDisable(GL_CULL_FACE);
  glDrawArraysInstanced(GL_TRIANGLE_STRIP, 0, 4, (GLsizei)count);
  glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
}
// The same quads kept on the card, for models that stand still. Free them with hg_mesh_free.
void hg_quads(size_t q);
uint64_t hg_stuff_keep(const float *d, size_t n) {
  enum { ST = 13 }; GLuint a, b; glGenVertexArrays(1, &a); glGenBuffers(1, &b); glBindVertexArray(a); hg_quads(n / ST / 4);
  glBindBuffer(GL_ARRAY_BUFFER, b); glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(n * 4), d, GL_STATIC_DRAW);
  static const int sz[5] = {3, 3, 4, 2, 1}; int off = 0;
  for (GLuint i = 0; i < 5; i++) { glEnableVertexAttribArray(i); glVertexAttribPointer(i, sz[i], GL_FLOAT, GL_FALSE, ST * 4, (const void *)(uintptr_t)(off * 4)); off += sz[i]; }
  glBindVertexArray(0); return (uint64_t)b << 32 | a;
}
void hg_stuff_draw(uint64_t m, uint32_t floats) { glBindVertexArray((GLuint)m); hg_quads(floats / 52); glDrawElements(GL_TRIANGLES, (GLsizei)(floats / 52 * 6), GL_UNSIGNED_INT, 0); }
// Textured quads for what is held and what lies about: pos3 normal3 color4 uv2 layer1.
void hg_stuff(const float *d, size_t n) {
  enum { ST = 13 }; static GLuint a, b, ib; static size_t cap; size_t q = n / ST / 4; if (!q) return;
  if (!a) { glGenVertexArrays(1, &a); glGenBuffers(1, &b); glGenBuffers(1, &ib); }
  glBindVertexArray(a); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, ib);
  if (q > cap) {
    cap = q < 2048 ? 2048 : q * 2; glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)(cap * 24), NULL, GL_STATIC_DRAW);
    uint32_t *o = glMapBufferRange(GL_ELEMENT_ARRAY_BUFFER, 0, (GLsizeiptr)(cap * 24), GL_MAP_WRITE_BIT | GL_MAP_INVALIDATE_BUFFER_BIT); if (!o) { cap = 0; return; }
    for (size_t i = 0; i < cap; i++) { uint32_t v = (uint32_t)i * 4, *p = o + i * 6; p[0] = v; p[1] = v + 1; p[2] = v + 2; p[3] = v; p[4] = v + 2; p[5] = v + 3; }
    glUnmapBuffer(GL_ELEMENT_ARRAY_BUFFER);
  }
  glBindBuffer(GL_ARRAY_BUFFER, b); glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(n * 4), d, GL_STREAM_DRAW);
  static const int sz[5] = {3, 3, 4, 2, 1}; int off = 0;
  for (GLuint i = 0; i < 5; i++) { glEnableVertexAttribArray(i); glVertexAttribPointer(i, sz[i], GL_FLOAT, GL_FALSE, ST * 4, (const void *)(uintptr_t)(off * 4)); off += sz[i]; }
  glDrawElements(GL_TRIANGLES, (GLsizei)(q * 6), GL_UNSIGNED_INT, 0);
}
