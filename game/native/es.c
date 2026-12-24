// What OpenGL ES 3.0 lacks or wants said otherwise. See gl.h. On a computer everything here goes straight through.
// BLOODCRAFT_ES=1 makes a computer draw with ES too, to try what a phone will show without one.
#define ES_ITSELF
#include <SDL3/SDL.h>
#include <stdio.h>
#include <string.h>
#include "gl.h"

int hg_es, es_two = 1, es_firsts = 1, es_tiles;
static int apple, cuts = 1, whole = 1, srgb_off = 1, timed = 1;
typedef void (SDLCALL *FromFn)(GLenum, GLsizei, GLenum, const void *, GLint);
typedef void (SDLCALL *StampFn)(GLuint, GLenum);
typedef void (SDLCALL *AnswerFn)(GLuint, GLenum, uint64_t *);
static FromFn from; static StampFn stamp; static AnswerFn answer;

static int has(const char *name) { return SDL_GL_ExtensionSupported(name); }
static void *find(const char *a, const char *b, const char *c) {
  void *f = (void *)SDL_GL_GetProcAddress(a); if (!f && b) f = (void *)SDL_GL_GetProcAddress(b); if (!f && c) f = (void *)SDL_GL_GetProcAddress(c); return f;
}
void es_begin(void) {
  const char *v = (const char *)glGetString(GL_VERSION); hg_es = v && !strncmp(v, "OpenGL ES", 9);
  GLint a = 0, b = 0; glGetIntegerv(GL_MAJOR_VERSION, &a); glGetIntegerv(GL_MINOR_VERSION, &b);
  if (hg_es) {
    apple = has("GL_APPLE_clip_distance"); cuts = apple || has("GL_EXT_clip_cull_distance"); whole = a * 10 + b >= 32 || has("GL_EXT_color_buffer_float"); es_two = has("GL_EXT_blend_func_extended"); srgb_off = has("GL_EXT_sRGB_write_control"); timed = has("GL_EXT_disjoint_timer_query");
    if (SDL_getenv("BLOODCRAFT_ES") && SDL_atoi(SDL_getenv("BLOODCRAFT_ES")) > 1) cuts = es_two = srgb_off = timed = whole = es_firsts = 0; // the least a phone can have
  }
  { const char *card = (const char *)glGetString(GL_RENDERER); es_tiles = hg_es || (card && strstr(card, "Apple")); }
  // A card may name something it then refuses, as the one in an emulated phone does. So it is asked.
  while (glGetError()) {}
  if (srgb_off) { glIsEnabled(GL_FRAMEBUFFER_SRGB); if (glGetError()) srgb_off = 0; }
  if (cuts) { glIsEnabled(GL_CLIP_DISTANCE0); if (glGetError()) cuts = 0; }
  if (!es_firsts) {} else if (!hg_es || a * 10 + b >= 32 || has("GL_EXT_draw_elements_base_vertex") || has("GL_OES_draw_elements_base_vertex")) from = (FromFn)find("glDrawElementsBaseVertex", "glDrawElementsBaseVertexEXT", "glDrawElementsBaseVertexOES");
  es_firsts = from != NULL;
  if (timed) { stamp = (StampFn)find("glQueryCounter", "glQueryCounterEXT", NULL); answer = (AnswerFn)find("glGetQueryObjectui64v", "glGetQueryObjectui64vEXT", NULL); }
  timed = timed && stamp && answer;
  if (hg_es) fprintf(stderr, "drawing with %s on %s: half floats %d, whole floats %d, cuts %d, two colors %d, first corner %d, timing %d\n", v, (const char *)glGetString(GL_RENDERER),
    a * 10 + b >= 32 || has("GL_EXT_color_buffer_half_float") || has("GL_EXT_color_buffer_float"), whole, cuts, es_two, es_firsts, timed);
  if (hg_es) { GLint n[4] = {0}; glGetIntegerv(GL_MAX_COMBINED_TEXTURE_IMAGE_UNITS, &n[0]); glGetIntegerv(GL_MAX_TEXTURE_IMAGE_UNITS, &n[1]); glGetIntegerv(GL_MAX_VERTEX_TEXTURE_IMAGE_UNITS, &n[2]); glGetIntegerv(GL_MAX_TEXTURE_SIZE, &n[3]);
    fprintf(stderr, "room for %d pictures at once, %d to color with and %d to place with, up to %d wide\n", n[0], n[1], n[2], n[3]); }
}
int es_timed(void) { return timed; }
int es_level(void) {
  static int is; if (is) return is; GLint a = 0, b = 0; glGetIntegerv(GL_MAJOR_VERSION, &a); glGetIntegerv(GL_MINOR_VERSION, &b); is = a * 10 + b;
  const char *e = SDL_getenv("BLOODCRAFT_GL"); if (e && SDL_atoi(e) >= 30 && SDL_atoi(e) < is) is = SDL_atoi(e); return is;
}
void es_ask(const char *file, int line, const char *call) {
  static struct { const char *f; int l; } seen[60]; static int n; GLenum e = glGetError(); if (!e) return;
  for (int i = 0; i < n; i++) if (seen[i].l == line && seen[i].f == file) return;
  if (n < 60) { seen[n].f = file; seen[n++].l = line; fprintf(stderr, "refused: %#x at %s:%d %s\n", e, file, line, call); }
}
// In a build for trying, what the card refused and in which program, a few times. Elsewhere this costs nothing.
void es_refused(const char *where) {
  static int on = -1, told, asked; if (on < 0) on = SDL_getenv("BLOODCRAFT_TRIAL") != NULL;
  if (!on || told > 7 || asked > 20000) return; // asking takes time too, and the numbers are to be true
  asked++;
  GLenum e = glGetError(); if (!e) return;
  GLint p = 0; char why[600] = ""; glGetIntegerv(GL_CURRENT_PROGRAM, &p); if (p) { glValidateProgram((GLuint)p); glGetProgramInfoLog((GLuint)p, sizeof why, NULL, why); }
  told++; fprintf(stderr, "refused: %#x %s, program %d %s\n", e, where, p, why); while (glGetError()) {}
}

#define CUT_YES "#define CUT_OUT out float gl_ClipDistance[1];\n#define CUT_AT(d) gl_ClipDistance[0] = (d)\n"
#define GLASS_YES "#define GLASS_OUT layout(location=0, index=0) out vec4 o; layout(location=0, index=1) out vec4 behind;\n#define GLASS_END\n"
#define CORNER_YES "#define CORNER gl_VertexID\n"
const char *es_head(int fragment) {
  static char b[2][1200];
  if (!hg_es) return "#version 330 core\n" CUT_YES GLASS_YES CORNER_YES "#define HERD samplerBuffer\n#define HERD_AT(i) texelFetch(herd, i)\n#line 2\n";
  snprintf(b[fragment != 0], sizeof b[0], "#version 300 es\n%s%sprecision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D; precision highp sampler2DArray; precision highp sampler2DShadow; precision highp sampler2DArrayShadow; precision highp usampler2D;\n"
    "#define ES 1\n%s%s%s#define HERD sampler2D\n#define HERD_AT(i) texelFetch(herd, ivec2((i) & 1023, (i) >> 10), 0)\n#line 2\n",
    !cuts || fragment ? "" : apple ? "#extension GL_APPLE_clip_distance : require\n" : "#extension GL_EXT_clip_cull_distance : require\n", es_two && fragment ? "#extension GL_EXT_blend_func_extended : require\n" : "",
    cuts ? CUT_YES : "#define CUT_OUT\n#define CUT_AT(d)\n",
    es_two ? GLASS_YES : "#define GLASS_OUT out vec4 o; vec4 behind;\n#define GLASS_END o.a = dot(behind.rgb, vec3(1.0 / 3.0));\n",
    es_firsts ? CORNER_YES : "uniform int first_corner;\n#define CORNER (gl_VertexID + first_corner)\n");
  return b[fragment != 0];
}
// Pictures of whole floats can't be drawn into everywhere; halves can, and are near enough.
GLint es_float(GLint in) { return whole ? in : in == GL_RGBA32F ? GL_RGBA16F : in == GL_R32F ? GL_R16F : in; }
// ES takes only the pairs that belong to a format, even when there is nothing to copy yet.
static void pair(GLint in, GLenum *f, GLenum *k, int empty) {
  switch (in) {
  case GL_DEPTH_COMPONENT24: *f = GL_DEPTH_COMPONENT; *k = GL_UNSIGNED_INT; return;
  case GL_R8: *f = GL_RED; if (empty) *k = GL_UNSIGNED_BYTE; return;
  case GL_RGBA8: case GL_SRGB8_ALPHA8: *f = GL_RGBA; if (empty) *k = GL_UNSIGNED_BYTE; return;
  case GL_R11F_G11F_B10F: *f = GL_RGB; *k = GL_FLOAT; return;
  case GL_R16F: case GL_R32F: *f = GL_RED; *k = GL_FLOAT; return;
  case GL_RG16F: *f = GL_RG; *k = GL_FLOAT; return;
  }
}
void es_image2(GLenum t, GLint l, GLint in, GLsizei w, GLsizei h, GLint b, GLenum f, GLenum k, const void *d) { if (hg_es) pair(in, &f, &k, !d); TIMED(glTexImage2D(t, l, in, w, h, b, f, k, d), "room for a picture", (int64_t)w * h); }
void es_image3(GLenum t, GLint l, GLint in, GLsizei w, GLsizei h, GLsizei z, GLint b, GLenum f, GLenum k, const void *d) { if (hg_es) pair(in, &f, &k, !d); TIMED(glTexImage3D(t, l, in, w, h, z, b, f, k, d), "room for pictures", (int64_t)w * h * z); }

// ES turns light into sRGB whenever the picture drawn into is one, and only some cards can be told not to.
static int lacks(GLenum what) { return hg_es && ((what == GL_FRAMEBUFFER_SRGB && !srgb_off) || (what == GL_CLIP_DISTANCE0 && !cuts)); }
void es_switch(GLenum what, int on) { if (lacks(what)) return; if (on) glEnable(what); else glDisable(what); }
GLboolean es_is(GLenum what) { return lacks(what) ? 0 : glIsEnabled(what); }
// Where the card can't count from a corner other than the first, the caller moves its buffers there instead (arena.c), or
// the shader adds it by itself (CORNER).
void es_from(GLenum mode, GLsizei n, GLenum type, const void *at, GLint base) {
  if (es_firsts) { from(mode, n, type, at, base); return; }
  GLint p = 0; glGetIntegerv(GL_CURRENT_PROGRAM, &p); GLint place = glGetUniformLocation((GLuint)p, "first_corner"); if (place >= 0) glUniform1i(place, base);
  glDrawElements(mode, n, type, at);
}
// 0 means the screen, except on an iPhone, where the screen is a surface like the others and has a number of its own.
void es_onto(GLenum t, GLuint f) {
#ifdef SDL_PLATFORM_IOS
  if (!f) f = (GLuint)SDL_GetNumberProperty(SDL_GetWindowProperties(SDL_GL_GetCurrentWindow()), SDL_PROP_WINDOW_UIKIT_OPENGL_FRAMEBUFFER_NUMBER, 0);
#endif
  glBindFramebuffer(t, f);
}
void es_stamp(GLuint q) { if (timed) stamp(q, GL_TIMESTAMP); }
void es_answer(GLuint q, uint64_t *o) { *o = 0; if (timed) answer(q, GL_QUERY_RESULT, o); }
