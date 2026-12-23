// Measuring help for `--bench`: how long this process has lived, what draws, and waiting for the GPU.
#define _GNU_SOURCE
#include <SDL3/SDL.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include "gl.h"
#include "port.h"

static uint64_t clock_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
static uint64_t born; __attribute__((constructor)) static void birth(void) { born = clock_ns(); }
uint64_t hf_age(void) { return clock_ns() - born; }
// Time this thread really ran, which other programs can't inflate.
uint64_t hf_cpu(void) { struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
// Waits for the GPU and says how long it took over everything since the last call.
uint64_t hf_finish(void) {
  static GLuint q; GLuint64 t = 0; if (!es_timed()) { glFinish(); return 0; }
  if (q) { glEndQuery(GL_TIME_ELAPSED); glFinish(); glGetQueryObjectui64v(q, GL_QUERY_RESULT, &t); } else { glGenQueries(1, &q); glFinish(); }
  glBeginQuery(GL_TIME_ELAPSED, q); return t;
}
int32_t hf_renderer(uint8_t *o, size_t n) {
  const char *r = (const char *)glGetString(GL_RENDERER), *v = (const char *)glGetString(GL_VERSION); char b[256]; int k = SDL_snprintf(b, sizeof b, "%s, GL %s", r ? r : "?", v ? v : "?");
  if (k > (int)sizeof b - 1) k = sizeof b - 1; if ((size_t)k > n) k = (int)n; memcpy(o, b, (size_t)k); return k;
}
