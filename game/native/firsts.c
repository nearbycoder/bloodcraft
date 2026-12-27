// What a program is first drawn with. A driver may keep part of making a program back until it knows what it draws into, how
// that is mixed with what is there, and how its corners lie in memory (Apple's does: it makes a pipeline for each), and then does
// it on the thread that draws. With BLOODCRAFT_START=1 every draw is looked at, and each new pairing of a program and such a
// state is written down, with how long that draw took and whether programs.c had rehearsed it. So are other calls that took
// over a millisecond. Off, a draw costs one test (`hg_tally.watch` in gl.h).
#define GL_PLAIN
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include "gl.h"

int hs_stamping(void); void hs_stamp(const uint8_t *s, size_t sn); int64_t hs_worked(void); // in slow.c
enum { MOST = 1024, SIDES = 8 };
typedef struct { GLuint p; char how[200]; } Seen;
static Seen seen[MOST]; static int n; static SDL_SpinLock lock; // our threads write here too
static char now[200]; static GLuint p; static int fresh; static Uint64 t0; static int64_t w0;

// Programs by the order they were asked for in, for a driver's own numbers change from start to start.
enum { NAMES = 4096 }; static int16_t order[NAMES];
void hg_asked(GLuint prog, int no) { if (prog < NAMES) order[prog] = (int16_t)(no + 1); }
int hg_order(GLuint prog) { return prog < NAMES ? order[prog] : 0; }

static int side_of(GLenum at, char *o, size_t room) {
  GLint is = 0, b = 0, a = 0, k = 0; glGetFramebufferAttachmentParameteriv(GL_DRAW_FRAMEBUFFER, at, GL_FRAMEBUFFER_ATTACHMENT_OBJECT_TYPE, &is); if (!is) return 0;
  int deep = at == GL_DEPTH_ATTACHMENT;
  glGetFramebufferAttachmentParameteriv(GL_DRAW_FRAMEBUFFER, at, deep ? GL_FRAMEBUFFER_ATTACHMENT_DEPTH_SIZE : GL_FRAMEBUFFER_ATTACHMENT_RED_SIZE, &b);
  if (deep) return snprintf(o, room, " deep%d", b);
  glGetFramebufferAttachmentParameteriv(GL_DRAW_FRAMEBUFFER, at, GL_FRAMEBUFFER_ATTACHMENT_ALPHA_SIZE, &a); glGetFramebufferAttachmentParameteriv(GL_DRAW_FRAMEBUFFER, at, GL_FRAMEBUFFER_ATTACHMENT_COMPONENT_TYPE, &k);
  GLint c = 0; glGetFramebufferAttachmentParameteriv(GL_DRAW_FRAMEBUFFER, at, GL_FRAMEBUFFER_ATTACHMENT_COLOR_ENCODING, &c);
  return snprintf(o, room, " %s%d%s", k == GL_FLOAT ? "float" : c == GL_SRGB && glIsEnabled(GL_FRAMEBUFFER_SRGB) ? "srgb" : "byte", b, a ? "a" : "");
}
// The state in words, short enough to compare: targets, blending, and size, kind, stride and step of each corner's numbers.
static void describe(char *o, size_t room) {
  GLint fb = 0; size_t k = 0; glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &fb); o[0] = 0;
  if (!fb) k += (size_t)snprintf(o, room, " window");
  else { k += (size_t)side_of(GL_COLOR_ATTACHMENT0, o + k, room - k); k += (size_t)side_of(GL_COLOR_ATTACHMENT1, o + k, room - k); k += (size_t)side_of(GL_DEPTH_ATTACHMENT, o + k, room - k); }
  if (glIsEnabled(GL_BLEND)) { GLint a, b; glGetIntegerv(GL_BLEND_SRC_RGB, &a); glGetIntegerv(GL_BLEND_DST_RGB, &b); k += (size_t)snprintf(o + k, room - k, " mix%x,%x", a, b); }
  GLboolean m[4]; glGetBooleanv(GL_COLOR_WRITEMASK, m); if (!m[3]) k += (size_t)snprintf(o + k, room - k, " noalpha");
  for (GLuint i = 0; i < SIDES && k + 24 < room; i++) {
    GLint on = 0, s = 0, t = 0, st = 0, d = 0; glGetVertexAttribiv(i, GL_VERTEX_ATTRIB_ARRAY_ENABLED, &on); if (!on) continue;
    glGetVertexAttribiv(i, GL_VERTEX_ATTRIB_ARRAY_SIZE, &s); glGetVertexAttribiv(i, GL_VERTEX_ATTRIB_ARRAY_TYPE, &t); glGetVertexAttribiv(i, GL_VERTEX_ATTRIB_ARRAY_STRIDE, &st); glGetVertexAttribiv(i, GL_VERTEX_ATTRIB_ARRAY_DIVISOR, &d);
    k += (size_t)snprintf(o + k, room - k, " %u:%d%c/%d%s", i, s, t == GL_FLOAT ? 'f' : 'u', st, d ? "each" : "");
  }
}
// 1 if this pairing is new. Then it is written down.
static int put(GLuint prog, const char *how) {
  SDL_LockSpinlock(&lock); int i = 0; while (i < n && (seen[i].p != prog || strcmp(seen[i].how, how))) i++;
  int is = i == n && n < MOST; if (is) { seen[n].p = prog; strcpy(seen[n++].how, how); }
  SDL_UnlockSpinlock(&lock); return is;
}
// Our threads rehearsed a program with what is set now.
void hg_rehearsed(GLuint prog) { char how[200]; describe(how, sizeof how); put(prog, how); }
void hg_draw_begins(void) {
  GLint c = 0; glGetIntegerv(GL_CURRENT_PROGRAM, &c); p = (GLuint)c; describe(now, sizeof now); fresh = put(p, now);
  t0 = SDL_GetTicksNS(); w0 = hs_worked();
}
void hg_draw_ends(void) {
  double took = (double)(SDL_GetTicksNS() - t0) / 1e6, own = (double)(hs_worked() - w0) / 1e6; if (!fresh && took < 1.0) return;
  char b[320]; int l = snprintf(b, sizeof b, "%s %d took %.2f ms, worked %.2f:%s", fresh ? "NEW for program" : "a draw with program", hg_order(p), took, own, now); hs_stamp((const uint8_t *)b, (size_t)l);
}
void hg_call_begins(void) { t0 = SDL_GetTicksNS(); w0 = hs_worked(); }
void hg_call_ends(const char *what, int64_t much) {
  double took = (double)(SDL_GetTicksNS() - t0) / 1e6; if (took < 1.0) return;
  char b[160]; int l = snprintf(b, sizeof b, "%s of %lld took %.2f ms, worked %.2f", what, (long long)much, took, (double)(hs_worked() - w0) / 1e6); hs_stamp((const uint8_t *)b, (size_t)l);
}
// The picture's parts as hg_mark names them, those over two milliseconds.
void hg_part_over(int32_t k) {
  static Uint64 at; static int64_t w; static int32_t was; Uint64 t = SDL_GetTicksNS(); int64_t c = hs_worked();
  if (k > was && at && t - at > 2000000) { char b[120]; int l = snprintf(b, sizeof b, "part %d of the picture took %.1f ms, worked %.1f", k, (double)(t - at) / 1e6, (double)(c - w) / 1e6); hs_stamp((const uint8_t *)b, (size_t)l); }
  at = SDL_GetTicksNS(); w = hs_worked(); was = k;
}
