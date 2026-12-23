// Every terrain mesh lives in a few big vertex buffers, so a whole view goes to the GPU in a few calls.
// Space is handed out in quads (four vertices of two words). See game/terrain.blood.
//
// A buffer never grows: when it is full another one is begun, so nothing is ever copied in the middle of play. Room that was
// given back is used again only once the GPU has finished the frames that may still draw from it. That is why new meshes can
// be written straight into it, without the driver having to wait or to make a copy.
//
// How a view is drawn depends on what the driver knows:
//   ORDERS  OpenGL 4.3: one list of orders for all pieces, read by the GPU itself.
//   LOOKUP  OpenGL 3.3 to 4.2, so every Mac: one call for all pieces too, but they can't bring a number of their own. The shader
//           looks up where its quad belongs in a table with a place for every STEP quads.
//   ONE     OpenGL ES 3.0: a call for each piece.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gl.h"

void hg_quads(size_t q); // in host.c: binds the shared index buffer, long enough for q quads
extern const int32_t hg_at_paint; // the list of units is in gfx.c

enum { ORDERS, LOOKUP, ONE };
enum { WRITE, STAGE, SEND }; // how a mesh gets there: straight into the buffer, through another one, or as the driver likes
enum { QUAD = 32, STEP = 64, PAGE_BITS = 21, PAGES = 256, IN_PAGE = (1 << PAGE_BITS) - 1, ROOM = PHONE ? 1 << 18 : 1 << 20 };
typedef struct { uint32_t at, n; } Span;
typedef struct { GLuint va, vb, table, view; uint32_t room, left; int thin; Span *gap; size_t gaps, cap; } Page;
static Page page[PAGES]; static int pages, way, sending; static uint32_t room, used, longest;
static GLuint places, orders; static PFNGLMULTIDRAWELEMENTSINDIRECTPROC draw;
static struct { uint32_t calls, last_calls, sent, bytes, worst_ns; uint64_t ns; } tally;

static void give(Page *p, uint32_t at, uint32_t n) {
  size_t lo = 0, hi = p->gaps; p->left += n;
  while (lo < hi) { size_t m = (lo + hi) / 2; if (p->gap[m].at < at) lo = m + 1; else hi = m; }
  int before = lo > 0 && p->gap[lo - 1].at + p->gap[lo - 1].n == at, after = lo < p->gaps && at + n == p->gap[lo].at;
  if (before && after) { p->gap[lo - 1].n += n + p->gap[lo].n; p->gaps--; memmove(p->gap + lo, p->gap + lo + 1, (p->gaps - lo) * sizeof *p->gap); }
  else if (before) p->gap[lo - 1].n += n;
  else if (after) { p->gap[lo].at = at; p->gap[lo].n += n; }
  else {
    if (p->gaps == p->cap) { p->cap = p->cap ? p->cap * 2 : 256; p->gap = realloc(p->gap, p->cap * sizeof *p->gap); }
    memmove(p->gap + lo + 1, p->gap + lo, (p->gaps - lo) * sizeof *p->gap); p->gap[lo] = (Span){at, n}; p->gaps++;
  }
}
static Page *open_page(uint32_t need, int thin);
static void begin(void) {
  static int once; if (once) return; once = 1;
  glGenBuffers(1, &places); glGenBuffers(1, &orders);
  draw = es_level() >= 43 ? (PFNGLMULTIDRAWELEMENTSINDIRECTPROC)SDL_GL_GetProcAddress("glMultiDrawElementsIndirect") : NULL;
  way = draw ? ORDERS : hg_es || PHONE ? ONE : LOOKUP;
#ifdef __APPLE__
  sending = PHONE ? SEND : WRITE;
#else
  sending = SEND;
#endif
  if (SDL_getenv("BLOODCRAFT_PIECES") && way == LOOKUP) way = SDL_atoi(SDL_getenv("BLOODCRAFT_PIECES")) ? LOOKUP : ONE; // to compare
  if (SDL_getenv("BLOODCRAFT_SEND")) sending = SDL_atoi(SDL_getenv("BLOODCRAFT_SEND")) % 3;
  if (!PHONE) { open_page(1, 0); open_page(1, 0); open_page(1, 1); } // enough for 512 blocks around, before anybody plays
}
static Page *open_page(uint32_t need, int thin) {
  if (pages == PAGES) return NULL;
  Page *p = &page[pages]; memset(p, 0, sizeof *p); p->thin = thin; p->room = thin ? ROOM / 4 : ROOM; while (p->room < need) p->room *= 2;
  if (p->room > IN_PAGE) return NULL;
  glGenVertexArrays(1, &p->va); glGenBuffers(1, &p->vb); glBindVertexArray(p->va);
  glBindBuffer(GL_ARRAY_BUFFER, p->vb); glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)p->room * QUAD, NULL, GL_DYNAMIC_DRAW);
  glEnableVertexAttribArray(0); glVertexAttribIPointer(0, 2, GL_UNSIGNED_INT, 8, 0); glBindVertexArray(0);
#if !PHONE
  if (way == LOOKUP) {
    glGenBuffers(1, &p->table); glGenTextures(1, &p->view); glBindBuffer(GL_TEXTURE_BUFFER, p->table); glBufferData(GL_TEXTURE_BUFFER, p->room / STEP * 16, NULL, GL_DYNAMIC_DRAW);
    glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_BUFFER, p->view); glTexBuffer(GL_TEXTURE_BUFFER, GL_RGBA32F, p->table);
  }
#endif
  room += p->room; pages++; give(p, 0, p->room); return p;
}

// ---- room given back, until the GPU is done with it ----
typedef struct { GLsync when; uint32_t *at, *n; size_t many, cap; } Batch;
enum { BATCHES = 8 };
static Batch batch[BATCHES]; static int now_at, oldest;
static uint32_t whole(uint32_t n) { return way == LOOKUP ? (n + STEP - 1) / STEP * STEP : n; }
static void settle(Batch *b) { for (size_t i = 0; i < b->many; i++) give(&page[b->at[i] >> PAGE_BITS], b->at[i] & IN_PAGE, b->n[i]); b->many = 0; if (b->when) glDeleteSync(b->when); b->when = 0; }
// Once a frame, before anything of it is drawn.
void hg_arena_turn(void) {
  tally.last_calls = tally.calls; tally.calls = 0;
  while (oldest != now_at) { GLenum r = glClientWaitSync(batch[oldest].when, 0, 0); if (r != GL_ALREADY_SIGNALED && r != GL_CONDITION_SATISFIED) break; settle(&batch[oldest]); oldest = (oldest + 1) % BATCHES; }
  int next = (now_at + 1) % BATCHES; if (!batch[now_at].many || next == oldest) return; // all under way: what comes back joins the last one
  batch[now_at].when = glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE, 0); now_at = next;
}
void hg_drop(uint32_t at, uint32_t n) {
  if (!n) return; Batch *b = &batch[now_at]; used -= n;
  if (b->many == b->cap) { b->cap = b->cap ? b->cap * 2 : 256; b->at = realloc(b->at, b->cap * 4); b->n = realloc(b->n, b->cap * 4); }
  b->at[b->many] = at; b->n[b->many++] = whole(n);
}

// ---- new meshes ----
static void put(GLuint to, size_t at, const void *d, size_t bytes) {
  if (sending == STAGE) {
    enum { RING = 8 << 20 }; static GLuint ring; static size_t head = RING; // begun again from the start in new memory; the driver keeps the old till it is read
    if (!ring) glGenBuffers(1, &ring);
    glBindBuffer(GL_COPY_READ_BUFFER, ring); size_t size = bytes > RING ? bytes : RING;
    if (head + bytes > size || bytes > RING) { glBufferData(GL_COPY_READ_BUFFER, (GLsizeiptr)size, NULL, GL_STREAM_DRAW); head = 0; }
    void *p = glMapBufferRange(GL_COPY_READ_BUFFER, (GLintptr)head, (GLsizeiptr)bytes, GL_MAP_WRITE_BIT | GL_MAP_UNSYNCHRONIZED_BIT | GL_MAP_INVALIDATE_RANGE_BIT);
    if (p) {
      memcpy(p, d, bytes); hg_tally.bytes += bytes; glUnmapBuffer(GL_COPY_READ_BUFFER); glBindBuffer(GL_COPY_WRITE_BUFFER, to);
      glCopyBufferSubData(GL_COPY_READ_BUFFER, GL_COPY_WRITE_BUFFER, (GLintptr)head, (GLintptr)at, (GLsizeiptr)bytes); head = bytes > RING ? RING : head + ((bytes + 255) & ~(size_t)255); return;
    }
  }
  glBindBuffer(GL_COPY_WRITE_BUFFER, to);
  if (sending == WRITE) {
    void *p = glMapBufferRange(GL_COPY_WRITE_BUFFER, (GLintptr)at, (GLsizeiptr)bytes, GL_MAP_WRITE_BIT | GL_MAP_UNSYNCHRONIZED_BIT | GL_MAP_INVALIDATE_RANGE_BIT);
    if (p) { memcpy(p, d, bytes); if (glUnmapBuffer(GL_COPY_WRITE_BUFFER)) { hg_tally.bytes += bytes; return; } }
  }
  glBufferSubData(GL_COPY_WRITE_BUFFER, (GLintptr)at, (GLsizeiptr)bytes, d);
}
static float origin[4];
// Where the meshes that follow belong: the x and z of their corner, and how many blocks a cube of theirs is wide.
void hg_place(int32_t x, int32_t z, int32_t w) { origin[0] = (float)x; origin[2] = (float)z; origin[3] = (float)w; }
// Stores a mesh and says which quad it starts at. What one sees through (`thin`) has buffers of its own: it is drawn from far to
// near, and that order would be lost between two buffers.
uint32_t hg_keep(const uint32_t *d, size_t words, int32_t thin) {
  uint32_t n = (uint32_t)(words / 8); if (!n) return 0;
  begin(); uint32_t need = whole(n); Page *p = NULL; size_t i = 0;
  for (int k = 0; k < pages && !p; k++) if (page[k].thin == thin && page[k].left >= need) for (i = 0; i < page[k].gaps; i++) if (page[k].gap[i].n >= need) { p = &page[k]; break; }
  if (!p) { p = open_page(need, thin); i = 0; if (!p) { static int told; if (!told++) fprintf(stderr, "bloodcraft: no more room for land\n"); return 0; } }
  uint32_t at = p->gap[i].at; p->gap[i].at += need; p->gap[i].n -= need; p->left -= need;
  if (!p->gap[i].n) { p->gaps--; memmove(p->gap + i, p->gap + i + 1, (p->gaps - i) * sizeof *p->gap); }
  uint64_t t = SDL_GetTicksNS(); put(p->vb, (size_t)at * QUAD, d, (size_t)n * QUAD);
  if (way == LOOKUP) {
    static float *f; static size_t cap; size_t k = need / STEP; if (k > cap) { cap = k * 2; f = realloc(f, cap * 16); }
    for (size_t j = 0; j < k; j++) memcpy(f + j * 4, origin, 16);
    put(p->table, (size_t)(at / STEP) * 16, f, k * 16);
  }
  t = SDL_GetTicksNS() - t; tally.sent++; tally.bytes += n * QUAD; tally.ns += t; if (t > tally.worst_ns) tally.worst_ns = (uint32_t)t;
  // Nobody could try this driver beforehand. If writing straight in makes it wait after all, another way is taken. One long
  // wait says nothing, for the computer may have been busy: half of them must be.
  static int tried, slow; slow += t > 300000; if (++tried == 64) {
    if (sending != SEND && slow > 32) { sending++; fprintf(stderr, "bloodcraft: sending land to the graphics chip was slow; trying another way\n"); }
    tried = slow = 0;
  }
  used += n; if (n > longest) longest = n;
  return (uint32_t)(p - page) << PAGE_BITS | at;
}

// Stores the solid quads of a chunk with those nobody can see through in front (ROCK in core/mesh.blood) and the rest behind, each
// in their old order. `cuts` comes with where the nine sections start, and leaves with where they start among the first, where among
// the second, and how many the first are.
uint32_t hg_keep_land(const uint32_t *d, size_t words, uint32_t *cuts, size_t n) {
  size_t quads = words / 8; if (n < 19) return 0;
  static uint32_t *to; static size_t cap; if (quads > cap) { cap = quads * 2; to = realloc(to, cap * QUAD); }
  size_t whole_ones = 0; for (size_t i = 0; i < quads; i++) whole_ones += (d[i * 8 + 1] >> 22 & 63) == 2;
  size_t a = 0, b = whole_ones; int k = 0; uint32_t from[9]; memcpy(from, cuts, sizeof from);
  for (size_t i = 0; i <= quads; i++) {
    while (k < 9 && from[k] <= i) { cuts[k] = (uint32_t)a; cuts[9 + k++] = (uint32_t)b; }
    if (i < quads) memcpy(to + ((d[i * 8 + 1] >> 22 & 63) == 2 ? a++ : b++) * 8, d + i * 8, QUAD);
  }
  cuts[18] = (uint32_t)whole_ones; return hg_keep(to, words, 0);
}

// ---- drawing ----
typedef struct { GLsizei *n; GLint *base; const void **zero; size_t many, cap; } Run; // what one call draws from one buffer
static void add(Run *r, const int32_t *p) {
  GLint base = (p[0] & IN_PAGE) * 4; if (r->many && r->base[r->many - 1] + r->n[r->many - 1] / 6 * 4 == base && (uint32_t)(r->n[r->many - 1] / 6 + p[1]) <= longest) { r->n[r->many - 1] += p[1] * 6; return; }
  if (r->many == r->cap) { r->cap = r->cap ? r->cap * 2 : 1024; r->n = realloc(r->n, r->cap * sizeof *r->n); r->base = realloc(r->base, r->cap * sizeof *r->base); r->zero = realloc(r->zero, r->cap * sizeof *r->zero); memset(r->zero, 0, r->cap * sizeof *r->zero); }
  r->n[r->many] = p[1] * 6; r->base[r->many++] = base;
}
static void lookup(const int32_t *p, size_t n) {
#if !PHONE
  static Run run[PAGES]; glVertexAttrib4f(1, 0, 0, 0, -9); // says that the table knows: TERRAIN_VS in light_shaders.blood
  for (size_t i = 0; i < n; i++) add(&run[p[i * 5] >> PAGE_BITS], p + i * 5);
  for (int k = 0; k < pages; k++) if (run[k].many) {
    glBindVertexArray(page[k].va); hg_quads(longest); glDisableVertexAttribArray(1);
    glActiveTexture(GL_TEXTURE0 + hg_at_paint); glBindTexture(GL_TEXTURE_BUFFER, page[k].view);
    if (!hg_tally.dry) glMultiDrawElementsBaseVertex(GL_TRIANGLES, run[k].n, GL_UNSIGNED_INT, run[k].zero, (GLsizei)run[k].many, run[k].base); hg_tally.draws++; hg_tally.pieces += run[k].many; run[k].many = 0; tally.calls++;
  }
#endif
}
static void one(const int32_t *p, size_t n) {
  int on = -1;
  for (size_t i = 0; i < n; i++, p += 5) {
    int k = p[0] >> PAGE_BITS; size_t at = (size_t)(p[0] & IN_PAGE); tally.calls++;
    if (k != on) { on = k; glBindVertexArray(page[k].va); glBindBuffer(GL_ARRAY_BUFFER, page[k].vb); hg_quads(longest); glDisableVertexAttribArray(1); if (es_firsts) glVertexAttribIPointer(0, 2, GL_UNSIGNED_INT, 8, 0); }
    glVertexAttrib4f(1, (float)p[2], 0, (float)p[3], (float)p[4]);
    if (es_firsts) { glDrawElementsBaseVertex(GL_TRIANGLES, p[1] * 6, GL_UNSIGNED_INT, 0, (GLint)at * 4); continue; }
    glVertexAttribIPointer(0, 2, GL_UNSIGNED_INT, 8, (const void *)(at * QUAD)); glDrawElements(GL_TRIANGLES, p[1] * 6, GL_UNSIGNED_INT, 0);
  }
}
static void by_orders(const int32_t *p, size_t n) {
  static uint32_t *o; static float *f; static size_t cap; if (n > cap) { cap = n * 2; o = realloc(o, cap * 20); f = realloc(f, cap * 16); }
  // Sorted by buffer, each keeping its order: there are few, so counting does.
  uint32_t many[PAGES] = {0}, from[PAGES], sum = 0; for (size_t i = 0; i < n; i++) many[p[i * 5] >> PAGE_BITS]++;
  for (int k = 0; k < pages; k++) { from[k] = sum; sum += many[k]; }
  for (size_t i = 0; i < n; i++, p += 5) {
    uint32_t at = from[p[0] >> PAGE_BITS]++, *c = o + at * 5; c[0] = (uint32_t)p[1] * 6; c[1] = 1; c[2] = 0; c[3] = (uint32_t)(p[0] & IN_PAGE) * 4; c[4] = at;
    float *g = f + at * 4; g[0] = (float)p[2]; g[1] = 0; g[2] = (float)p[3]; g[3] = (float)p[4];
  }
  glBindBuffer(GL_DRAW_INDIRECT_BUFFER, orders); glBufferData(GL_DRAW_INDIRECT_BUFFER, (GLsizeiptr)(n * 20), o, GL_STREAM_DRAW);
  glBindBuffer(GL_ARRAY_BUFFER, places); glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(n * 16), f, GL_STREAM_DRAW);
  for (int k = 0; k < pages; k++) if (many[k]) {
    glBindVertexArray(page[k].va); hg_quads(longest); glBindBuffer(GL_ARRAY_BUFFER, places);
    glEnableVertexAttribArray(1); glVertexAttribPointer(1, 4, GL_FLOAT, GL_FALSE, 16, 0); glVertexAttribDivisor(1, 1);
    if (!hg_tally.dry) draw(GL_TRIANGLES, GL_UNSIGNED_INT, (const void *)((uintptr_t)(from[k] - many[k]) * 20), (GLsizei)many[k], 0); tally.calls++; hg_tally.draws++; hg_tally.pieces += many[k];
  }
}
// Draws pieces of the buffers. Each is five numbers: first quad, how many, and the origin's x, z and w. The origin reaches the
// shader as attribute 1, or by the table.
void hg_pieces(const int32_t *p, size_t len) {
  size_t n = len / 5; if (!n || !pages) return;
  // From far to near, a change of buffer ends a call, so that the order holds.
  if (way != ONE && page[p[0] >> PAGE_BITS].thin) {
    size_t from = 0; for (size_t i = 1; i <= n; i++) if (i == n || p[i * 5] >> PAGE_BITS != p[from * 5] >> PAGE_BITS) { (way == LOOKUP ? lookup : by_orders)(p + from * 5, i - from); from = i; }
    return;
  }
  (way == LOOKUP ? lookup : way == ONE ? one : by_orders)(p, n);
}
// Room in the buffers and how much of it is in use, in quads.
uint32_t hg_room(void) { return room; }
uint32_t hg_used(void) { return used; }
extern uint32_t hg_herd_calls(void); // in pelt.c
// The last frame's calls for land and for creatures, buffers, the way of drawing and of sending, then since the last time this was
// asked: meshes sent, their kilobytes, the microseconds that took and the worst of them.
void hg_land_tally(int32_t *o, size_t n) {
  if (n < 9) return;
  o[0] = (int32_t)tally.last_calls; o[1] = (int32_t)hg_herd_calls(); o[2] = pages; o[3] = way; o[4] = sending;
  o[5] = (int32_t)tally.sent; o[6] = (int32_t)(tally.bytes / 1024); o[7] = (int32_t)(tally.ns / 1000); o[8] = (int32_t)(tally.worst_ns / 1000);
  tally.sent = tally.bytes = tally.worst_ns = 0; tally.ns = 0;
}
