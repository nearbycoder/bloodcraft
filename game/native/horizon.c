// Land out to the horizon: every tract lies in one array of whole numbers, four to a layer, and all in view are drawn by
// one call that lays the same grid over each. game/horizon.blood says which; core/tract.blood says what the numbers mean.
#include <stdint.h>
#include <stdlib.h>
#include "gl.h"

extern const int32_t hg_at_paint, hg_at_work;    // both are bound right before each use, so they can be shared
enum { SIDE = 64, ROW = SIDE + 1, WORDS = 4, HEM = ROW * ROW, COVER = 128 };
static struct { GLuint va, ix, at, stood; GLsizei count; } hz;
// Both sides of a gate have tracts of their own; `on` says whose is meant. See hg_bank in gfx.c.
static struct { GLuint tracts, cover, faces; int slots; GLsizei stand; } sides[2], *on = sides;
void hg_horizon_side(int32_t k) { on = &sides[k != 0]; }

static void grid(void) {
  // Cells go in bands eight wide, so that a corner is still remembered when the next row asks for it again.
  size_t n = 0; uint16_t *o = malloc((SIDE * SIDE + SIDE * 4) * 6 * sizeof *o); if (!o) return;
  for (int band = 0; band < SIDE; band += 8) for (int j = 0; j < SIDE; j++) for (int i = band; i < band + 8; i++) {
    uint16_t a = (uint16_t)(j * ROW + i), b = (uint16_t)(a + 1), c = (uint16_t)(a + ROW), d = (uint16_t)(c + 1);
    o[n++] = a; o[n++] = c; o[n++] = d; o[n++] = a; o[n++] = d; o[n++] = b;
  }
  // A hem hangs from each side, for the moments when the neighbour is much coarser.
  for (int s = 0; s < 4; s++) for (int k = 0; k < SIDE; k++) {
    int e = s == 0 ? k : s == 1 ? SIDE * ROW + k : s == 2 ? k * ROW : k * ROW + SIDE, f = s < 2 ? e + 1 : e + ROW, g = HEM + s * ROW + k;
    o[n++] = (uint16_t)e; o[n++] = (uint16_t)g; o[n++] = (uint16_t)(g + 1); o[n++] = (uint16_t)e; o[n++] = (uint16_t)(g + 1); o[n++] = (uint16_t)f;
  }
  glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)(n * sizeof *o), o, GL_STATIC_DRAW); hz.count = (GLsizei)n; free(o);
}
static void plain(GLenum t, GLint wrap) {
  glTexParameteri(t, GL_TEXTURE_MIN_FILTER, GL_NEAREST); glTexParameteri(t, GL_TEXTURE_MAG_FILTER, GL_NEAREST); glTexParameteri(t, GL_TEXTURE_WRAP_S, wrap); glTexParameteri(t, GL_TEXTURE_WRAP_T, wrap);
}
// Makes room for this many tracts and forgets those there were. The last is where colors are kept.
void hg_horizon_room(int32_t slots) {
  if (!hz.va) {
    glGenVertexArrays(1, &hz.va); glGenBuffers(1, &hz.ix); glGenBuffers(1, &hz.at); glBindVertexArray(hz.va); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, hz.ix); grid();
    glBindBuffer(GL_ARRAY_BUFFER, hz.at); for (GLuint i = 0; i < 2; i++) { glEnableVertexAttribArray(i); glVertexAttribPointer(i, 4, GL_FLOAT, GL_FALSE, 32, (const void *)(uintptr_t)(i * 16)); glVertexAttribDivisor(i, 1); }
    glBindVertexArray(0);
  }
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindSampler((GLuint)hg_at_work, 0);
  if (on->tracts) glDeleteTextures(1, &on->tracts);
  on->tracts = 0; on->slots = 0; if (slots < 1) { if (on->faces) glDeleteBuffers(1, &on->faces); on->faces = 0; on->stand = 0; if (on->cover) glDeleteTextures(1, &on->cover); on->cover = 0; return; }
  glGenTextures(1, &on->tracts); glBindTexture(GL_TEXTURE_2D_ARRAY, on->tracts); plain(GL_TEXTURE_2D_ARRAY, GL_CLAMP_TO_EDGE);
  glTexImage3D(GL_TEXTURE_2D_ARRAY, 0, GL_RGBA32UI, ROW * 2, ROW * 2, (slots + 3) / 4, 0, GL_RGBA_INTEGER, GL_UNSIGNED_INT, NULL); on->slots = slots;
  if (!on->cover) { glGenTextures(1, &on->cover); glBindTexture(GL_TEXTURE_2D, on->cover); plain(GL_TEXTURE_2D, GL_REPEAT); glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, COVER, COVER, 0, GL_RED, GL_UNSIGNED_BYTE, NULL); }
}
void hg_horizon_put(int32_t slot, const uint32_t *d, size_t n) {
  if (!on->tracts || slot < 0 || slot >= on->slots || n < (size_t)ROW * ROW * WORDS) return;
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindSampler((GLuint)hg_at_work, 0); glBindTexture(GL_TEXTURE_2D_ARRAY, on->tracts);
  glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, (slot & 1) * ROW, ((slot >> 1) & 1) * ROW, slot >> 2, ROW, ROW, 1, GL_RGBA_INTEGER, GL_UNSIGNED_INT, d);
}
// Which chunks are drawn from something better, a byte for each, 0 to 255 as they fade in.
void hg_horizon_cover(const uint8_t *d, size_t n) {
  if (!on->cover || n < COVER * COVER) return;
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindSampler((GLuint)hg_at_work, 0); glBindTexture(GL_TEXTURE_2D, on->cover);
  glPixelStorei(GL_UNPACK_ALIGNMENT, 1); glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, COVER, COVER, GL_RED, GL_UNSIGNED_BYTE, d); glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
}
// Eight numbers a tract, for the program in use.
void hg_horizon_draw(const float *d, size_t n) {
  if (!on->tracts || n < 8) return;
  GLint p = 0; glGetIntegerv(GL_CURRENT_PROGRAM, &p); static GLint was, tracts, cover;
  if (p != was) { was = p; tracts = glGetUniformLocation(p, "tracts"); cover = glGetUniformLocation(p, "covered"); }
  glUniform1i(tracts, hg_at_paint); glUniform1i(cover, hg_at_work);
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindSampler((GLuint)hg_at_paint, 0); glBindTexture(GL_TEXTURE_2D_ARRAY, on->tracts);
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindSampler((GLuint)hg_at_work, 0); glBindTexture(GL_TEXTURE_2D, on->cover);
  glBindVertexArray(hz.va); glBindBuffer(GL_ARRAY_BUFFER, hz.at); glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(n * 4), d, GL_STREAM_DRAW);
  // A roof is seen from below, where its faces turn the other way.
  int turned = 0; for (size_t i = 3; i < n; i += 8) turned |= d[i] < 0;
  turned = turned && glIsEnabled(GL_CULL_FACE); if (turned) glDisable(GL_CULL_FACE);
  WATCHED(glDrawElementsInstanced(GL_TRIANGLES, hz.count, GL_UNSIGNED_SHORT, 0, (GLsizei)(n / 8))); if (turned) glEnable(GL_CULL_FACE);
}
// Faces of what stands on the land, two numbers each (core/relic.blood), from the face `at` on. With `room` for that many
// faces everything there was is forgotten first.
void hg_horizon_stand(const uint32_t *d, size_t n, int32_t at, int32_t room) {
  if (!on->faces) glGenBuffers(1, &on->faces);
  glBindBuffer(GL_ARRAY_BUFFER, on->faces); if (room > 0) { glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)room * 8, NULL, GL_DYNAMIC_DRAW); on->stand = room; }
  if (at >= 0 && (size_t)at + n / 2 <= (size_t)on->stand && n) glBufferSubData(GL_ARRAY_BUFFER, (GLintptr)at * 8, (GLsizeiptr)(n * 4), d);
}
// Those of `from` up to `to`, with the program in use, right after the land and with its pictures still bound.
void hg_horizon_standing(int32_t from, int32_t to) {
  if (!on->faces || !on->tracts || to > on->stand || from >= to) return;
  if (!hz.stood) { glGenVertexArrays(1, &hz.stood); glBindVertexArray(hz.stood); glEnableVertexAttribArray(0); glVertexAttribDivisor(0, 1); }
  GLint p = 0; glGetIntegerv(GL_CURRENT_PROGRAM, &p); static GLint was, tracts, cover;
  if (p != was) { was = p; tracts = glGetUniformLocation(p, "tracts"); cover = glGetUniformLocation(p, "covered"); }
  glUniform1i(tracts, hg_at_paint); glUniform1i(cover, hg_at_work);
  glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindSampler((GLuint)hg_at_paint, 0); glBindTexture(GL_TEXTURE_2D_ARRAY, on->tracts);
  glActiveTexture(GL_TEXTURE0 + hg_at_work); glBindSampler((GLuint)hg_at_work, 0); glBindTexture(GL_TEXTURE_2D, on->cover);
  glBindVertexArray(hz.stood); glBindBuffer(GL_ARRAY_BUFFER, on->faces); glVertexAttribIPointer(0, 2, GL_UNSIGNED_INT, 8, (const void *)((uintptr_t)from * 8));
  int cull = glIsEnabled(GL_CULL_FACE); if (cull) glDisable(GL_CULL_FACE);
  glDrawArraysInstanced(GL_TRIANGLE_STRIP, 0, 4, to - from); if (cull) glEnable(GL_CULL_FACE);
}
