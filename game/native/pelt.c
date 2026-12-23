// Creatures: a buffer of numbers a frame that the shaders in game/herd_shaders.blood grow skins from.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "gl.h"

void hg_quads(size_t q); // in host.c: binds the shared index buffer, long enough for q quads

enum { ORDER = 5 };
extern const int32_t hg_at_paint; // the list of units is in gfx.c
static GLuint va, bones, view, lists, orders;
static uint32_t *held; static size_t many, cap;
static float *mine; static size_t mine_n, mine_cap; static int mine_new; // ES: gathered here and sent as a picture 1024 wide
 // the orders themselves, for where the card can't read them
static PFNGLMULTIDRAWELEMENTSINDIRECTPROC all;

// Which corners make up each kind of part. Sent once.
void hg_herd_lists(const uint32_t *c, size_t n) {
  if (va) return;
  glGenVertexArrays(1, &va); glGenBuffers(1, &bones); glGenBuffers(1, &lists); glGenBuffers(1, &orders); glGenTextures(1, &view);
  glBindVertexArray(va); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, lists); glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)(n * 4), c, GL_STATIC_DRAW);
  if (es_level() >= 43) all = (PFNGLMULTIDRAWELEMENTSINDIRECTPROC)SDL_GL_GetProcAddress("glMultiDrawElementsIndirect");
}
static uint32_t calls, last_calls; uint32_t hg_herd_calls(void) { return last_calls; }
// Makes room for this frame's numbers, then takes them piece by piece.
void hg_herd_begin(uint32_t n) {
  if (!va) return;
  if (hg_es) {
    mine_n = n ? n : 4; if (mine_n > mine_cap) { mine_cap = (mine_n + 4095) / 4096 * 4096 * 2; mine = realloc(mine, mine_cap * 4); }
    mine_new = 1; return;
  }
#if !PHONE
  glBindBuffer(GL_TEXTURE_BUFFER, bones); glBufferData(GL_TEXTURE_BUFFER, (GLsizeiptr)(n ? n : 4) * 4, NULL, GL_STREAM_DRAW);
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_BUFFER, view); glTexBuffer(GL_TEXTURE_BUFFER, GL_RGBA32F, bones);
#endif
}
static void picture(void) {
  if (!hg_es) {
#if !PHONE
    glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_BUFFER, view); // the land's table lies on this unit too
#endif
    return;
  }
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_2D, view); if (!mine_new) return; // the painter uses this unit too
  size_t wide = 1024, high = (mine_n + 4095) / 4096; mine_new = 0;
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA32F, (GLsizei)wide, (GLsizei)high, 0, GL_RGBA, GL_FLOAT, mine);
}
void hg_herd_put(uint32_t at, const float *d, size_t n) {
  if (hg_es) { if (at + n <= mine_n) memcpy(mine + at, d, n * 4); return; }
  if (va && n) { glBindBuffer(GL_TEXTURE_BUFFER, bones); glBufferSubData(GL_TEXTURE_BUFFER, (GLintptr)at * 4, (GLsizeiptr)(n * 4), d); } }
void hg_herd_orders(const uint32_t *o, size_t n) {
  many = n / ORDER; last_calls = calls; calls = 0; if (!va || !many) return;
  if (all) { glBindBuffer(GL_DRAW_INDIRECT_BUFFER, orders); glBufferData(GL_DRAW_INDIRECT_BUFFER, (GLsizeiptr)(n * 4), o, GL_STREAM_DRAW); return; }
  if (n > cap) { cap = n * 2; held = realloc(held, cap * 4); }
  memcpy(held, o, n * 4);
}
// Draws the first n parts.
void hg_herd_skins(uint32_t n) {
  if (n > many) n = (uint32_t)many;
  if (!va || !n) return;
  picture(); glBindVertexArray(va); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, lists);
  if (all) { glBindBuffer(GL_DRAW_INDIRECT_BUFFER, orders); hg_tally.draws++; hg_tally.pieces += n; if (!hg_tally.dry) all(GL_TRIANGLES, GL_UNSIGNED_INT, 0, (GLsizei)n, 0); calls++; return; }
#if !PHONE
  if (!hg_es) {
    static GLsizei *c; static const void **at; static GLint *base; static uint32_t room;
    if (n > room) { room = n * 2; c = realloc(c, room * sizeof *c); at = realloc(at, room * sizeof *at); base = realloc(base, room * sizeof *base); }
    for (uint32_t i = 0; i < n; i++) { const uint32_t *o = held + i * ORDER; c[i] = (GLsizei)o[0]; at[i] = (const void *)((uintptr_t)o[2] * 4); base[i] = (GLint)o[3]; }
    if (!hg_tally.dry) glMultiDrawElementsBaseVertex(GL_TRIANGLES, c, GL_UNSIGNED_INT, at, (GLsizei)n, base); calls++; hg_tally.draws++; hg_tally.pieces += n; return;
  }
#endif
  calls += n;
  for (const uint32_t *o = held; n; n--, o += ORDER) glDrawElementsBaseVertex(GL_TRIANGLES, (GLsizei)o[0], GL_UNSIGNED_INT, (const void *)((uintptr_t)o[2] * 4), (GLint)o[3]);
}
void hg_herd_quads(uint32_t n) { if (va && n) { picture(); glBindVertexArray(va); hg_quads(n); glDrawElements(GL_TRIANGLES, (GLsizei)n * 6, GL_UNSIGNED_INT, 0); } }
