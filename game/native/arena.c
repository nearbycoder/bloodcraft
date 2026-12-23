// Every terrain mesh lives in one big vertex buffer, so a whole view goes to the GPU in one call.
// Space is handed out in quads (four vertices of two words). See game/terrain.blood.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "gl.h"

void hg_quads(size_t q); // in host.c: binds the shared index buffer, long enough for q quads

enum { QUAD = 32 };
typedef struct { uint32_t at, n; } Span;
static struct { GLuint va, vb, places, orders; uint32_t room, used, longest; Span *gap; size_t gaps, cap; int many; PFNGLMULTIDRAWELEMENTSINDIRECTPROC draw; } ar;

static void aim(void) { // points the vertex array at the buffer
  glBindVertexArray(ar.va); glBindBuffer(GL_ARRAY_BUFFER, ar.vb);
  glEnableVertexAttribArray(0); glVertexAttribIPointer(0, 2, GL_UNSIGNED_INT, 8, 0);
}
static void add_gap(size_t i, uint32_t at, uint32_t n) {
  if (ar.gaps == ar.cap) { ar.cap = ar.cap ? ar.cap * 2 : 256; ar.gap = realloc(ar.gap, ar.cap * sizeof *ar.gap); }
  memmove(ar.gap + i + 1, ar.gap + i, (ar.gaps - i) * sizeof *ar.gap); ar.gap[i] = (Span){at, n}; ar.gaps++;
}
static void give(uint32_t at, uint32_t n) {
  size_t lo = 0, hi = ar.gaps;
  while (lo < hi) { size_t m = (lo + hi) / 2; if (ar.gap[m].at < at) lo = m + 1; else hi = m; }
  int before = lo > 0 && ar.gap[lo - 1].at + ar.gap[lo - 1].n == at, after = lo < ar.gaps && at + n == ar.gap[lo].at;
  if (before && after) { ar.gap[lo - 1].n += n + ar.gap[lo].n; ar.gaps--; memmove(ar.gap + lo, ar.gap + lo + 1, (ar.gaps - lo) * sizeof *ar.gap); }
  else if (before) ar.gap[lo - 1].n += n;
  else if (after) { ar.gap[lo].at = at; ar.gap[lo].n += n; }
  else add_gap(lo, at, n);
}
static void grow(uint32_t need) {
  uint32_t room = ar.room ? ar.room : 1u << 18; while (room < ar.room + need) room *= 2;
  GLuint b; glGenBuffers(1, &b); glBindBuffer(GL_COPY_WRITE_BUFFER, b); glBufferData(GL_COPY_WRITE_BUFFER, (GLsizeiptr)room * QUAD, NULL, GL_DYNAMIC_DRAW);
  if (ar.vb) { glBindBuffer(GL_COPY_READ_BUFFER, ar.vb); glCopyBufferSubData(GL_COPY_READ_BUFFER, GL_COPY_WRITE_BUFFER, 0, 0, (GLsizeiptr)ar.room * QUAD); glDeleteBuffers(1, &ar.vb); }
  uint32_t was = ar.room; ar.vb = b; ar.room = room; give(was, room - was); aim(); glBindVertexArray(0);
}
static void begin(void) {
  if (ar.va) return;
  glGenVertexArrays(1, &ar.va); glGenBuffers(1, &ar.places); glGenBuffers(1, &ar.orders);
  GLint a = 0, b = 0; glGetIntegerv(GL_MAJOR_VERSION, &a); glGetIntegerv(GL_MINOR_VERSION, &b);
  ar.draw = (PFNGLMULTIDRAWELEMENTSINDIRECTPROC)SDL_GL_GetProcAddress("glMultiDrawElementsIndirect");
  ar.many = a * 10 + b >= 43 && ar.draw;
}
// Stores a mesh and says which quad it starts at.
uint32_t hg_keep(const uint32_t *d, size_t words) {
  uint32_t n = (uint32_t)(words / 8); if (!n) return 0;
  begin(); size_t i = 0;
  for (;;) { for (i = 0; i < ar.gaps && ar.gap[i].n < n; i++); if (i < ar.gaps) break; grow(n); }
  uint32_t at = ar.gap[i].at; ar.gap[i].at += n; ar.gap[i].n -= n;
  if (!ar.gap[i].n) { ar.gaps--; memmove(ar.gap + i, ar.gap + i + 1, (ar.gaps - i) * sizeof *ar.gap); }
  glBindBuffer(GL_COPY_WRITE_BUFFER, ar.vb); glBufferSubData(GL_COPY_WRITE_BUFFER, (GLintptr)at * QUAD, (GLsizeiptr)n * QUAD, d);
  ar.used += n; if (n > ar.longest) ar.longest = n;
  return at;
}
void hg_drop(uint32_t at, uint32_t n) { if (n) { give(at, n); ar.used -= n; } }
// Draws pieces of the buffer. Each is five numbers: first quad, how many, and the origin's x, z and
// w. The origin reaches the shader as attribute 1.
void hg_pieces(const int32_t *p, size_t len) {
  size_t n = len / 5; if (!n || !ar.va) return;
  static uint32_t *o; static float *f; static size_t cap;
  if (!ar.many) {
    aim(); hg_quads(ar.longest); glDisableVertexAttribArray(1);
    for (size_t i = 0; i < n; i++, p += 5) {
      glVertexAttrib4f(1, (float)p[2], 0, (float)p[3], (float)p[4]);
      if (es_firsts) { glDrawElementsBaseVertex(GL_TRIANGLES, p[1] * 6, GL_UNSIGNED_INT, 0, p[0] * 4); continue; }
      glVertexAttribIPointer(0, 2, GL_UNSIGNED_INT, 8, (const void *)((uintptr_t)p[0] * QUAD)); glDrawElements(GL_TRIANGLES, p[1] * 6, GL_UNSIGNED_INT, 0);
    }
    return;
  }
  if (n > cap) { cap = n * 2; o = realloc(o, cap * 20); f = realloc(f, cap * 16); }
  for (size_t i = 0; i < n; i++, p += 5) {
    uint32_t *c = o + i * 5; c[0] = (uint32_t)p[1] * 6; c[1] = 1; c[2] = 0; c[3] = (uint32_t)p[0] * 4; c[4] = (uint32_t)i;
    float *g = f + i * 4; g[0] = (float)p[2]; g[1] = 0; g[2] = (float)p[3]; g[3] = (float)p[4];
  }
  glBindVertexArray(ar.va); hg_quads(ar.longest);
  glBindBuffer(GL_ARRAY_BUFFER, ar.places); glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(n * 16), f, GL_STREAM_DRAW);
  glEnableVertexAttribArray(1); glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 16, 0); glVertexAttribDivisor(1, 1);
  glBindBuffer(GL_DRAW_INDIRECT_BUFFER, ar.orders); glBufferData(GL_DRAW_INDIRECT_BUFFER, (GLsizeiptr)(n * 20), o, GL_STREAM_DRAW);
  ar.draw(GL_TRIANGLES, GL_UNSIGNED_INT, 0, (GLsizei)n, 0);
}
// Room in the buffer and how much of it is in use, in quads.
uint32_t hg_room(void) { return ar.room; }
uint32_t hg_used(void) { return ar.used; }
