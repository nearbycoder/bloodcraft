// Include it after SDL. OpenGL 3.3 on a computer and OpenGL ES 3.0 on a phone, so the files beside this one read the same on both.
// ES lacks a few calls and is stricter about others; those go through es.c, which passes them straight on on a computer.
#pragma once
#include <SDL3/SDL_platform_defines.h>
#ifdef __EMSCRIPTEN__
#define WEB 1 // a page in a browser: draws like a phone, with WebGL 2, and is held like a computer
void hw_wait_picture(void); // until the browser wants the next one; in web/native/web.c
#else
#define WEB 0
#endif
#if defined(SDL_PLATFORM_ANDROID) || defined(SDL_PLATFORM_IOS) || WEB
#define PHONE 1
#ifdef SDL_PLATFORM_IOS
#include <OpenGLES/ES3/gl.h>
#include <OpenGLES/ES3/glext.h>
#else
#include <GLES3/gl3.h>
#include <GLES2/gl2ext.h>
#endif
#ifndef GL_APIENTRYP
#define GL_APIENTRYP *
#endif
#ifndef GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT
#define GL_TEXTURE_MAX_ANISOTROPY_EXT 0x84FE
#define GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT 0x84FF
#endif
#ifndef GL_FRAMEBUFFER_SRGB
#define GL_FRAMEBUFFER_SRGB 0x8DB9
#endif
#ifndef GL_CLIP_DISTANCE0
#define GL_CLIP_DISTANCE0 0x3000
#endif
#ifndef GL_SRC1_COLOR
#define GL_SRC1_COLOR 0x88F9
#endif
#define GL_WRITE_ONLY 0x88B9
#define GL_TIMESTAMP 0x8E28
#define GL_TIME_ELAPSED 0x88BF
#define GL_DRAW_INDIRECT_BUFFER 0x8F3F
#define GL_TEXTURE_BUFFER 0x8C2A
typedef void (GL_APIENTRYP PFNGLCOPYIMAGESUBDATAPROC)(GLuint, GLenum, GLint, GLint, GLint, GLint, GLuint, GLenum, GLint, GLint, GLint, GLint, GLsizei, GLsizei, GLsizei);
typedef void (GL_APIENTRYP PFNGLMULTIDRAWELEMENTSINDIRECTPROC)(GLenum mode, GLenum type, const void *indirect, GLsizei drawcount, GLsizei stride);
#else
#define PHONE 0
#ifdef _WIN32
#include "gl_win.h"
#else
#ifndef GL_GLEXT_PROTOTYPES
#define GL_GLEXT_PROTOTYPES
#endif
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#endif
#endif
#ifndef _WIN32
// Every other system links each call. NULL: none is missing.
static inline const char *gl_ready(void) { return 0; }
#endif
#include <stddef.h>
#include <stdint.h>

extern int hg_es; // 1 when what draws is OpenGL ES
#if WEB
extern double hw_waited; // milliseconds spent waiting for the browser, which are no work: see web/native/web.c
#endif
extern int es_tiles; // whether the chip draws in tiles, as phones and newer Macs do
extern int es_two;  // whether a shader may answer two colors for one place, as glass does
extern int es_firsts; // whether a draw may count its corners from another than the first
GLint es_float(GLint in); // the format to ask for when a picture of whole floats is drawn into
void es_note(const char *what, ...); // to the log and to the report a player can copy
const char *es_notes(void);
void es_begin(void); // once the context is there
int es_level(void); // the version times ten, 33 for 3.3; never more than BLOODCRAFT_GL says, to try what a Mac (41) draws with
// The text a shader starts with, in place of its first line.
const char *es_head(int fragment, const char *text, size_t n);

void es_image2(GLenum t, GLint l, GLint in, GLsizei w, GLsizei h, GLint b, GLenum f, GLenum k, const void *d);
void es_image3(GLenum t, GLint l, GLint in, GLsizei w, GLsizei h, GLsizei z, GLint b, GLenum f, GLenum k, const void *d);
void es_switch(GLenum what, int on);
GLboolean es_is(GLenum what);
void es_from(GLenum mode, GLsizei n, GLenum type, const void *at, GLint base);
void es_onto(GLenum t, GLuint f);
void es_stamp(GLuint q);
void es_answer(GLuint q, uint64_t *o);
void es_refused(const char *where); // says what went wrong, in a build for trying
int es_timed(void); // whether the card can say how long it took
// Pictures onto layers of an array. A plain blit there goes wrong on some phones, see es.c.
int es_spoilt(const char *what);
extern int es_way;
int es_copies(void); // whether a layer of depths can be copied onto another
void es_blit(int x0, int y0, int x1, int y1, GLuint to, int level, int layer, int w, int h, int upside_down, GLint in, GLenum how);
void es_layers(GLuint from, GLuint to, int n, int level, int w, GLint in);
int es_depths(GLuint t, int from, int to, int w, int h);
#ifndef ES_ITSELF
#undef glTexImage2D
#undef glTexImage3D
#undef glEnable
#undef glDisable
#undef glIsEnabled
#undef glDrawElementsBaseVertex
#undef glQueryCounter
#undef glGetQueryObjectui64v
#undef glDrawBuffer
#undef glBindFramebuffer
#define glTexImage2D es_image2
#define glTexImage3D es_image3
#define glEnable(w) es_switch(w, 1)
#define glDisable(w) es_switch(w, 0)
#define glIsEnabled es_is
#define glBindFramebuffer es_onto
#define glDrawElementsBaseVertex es_from
#define glQueryCounter(q, what) es_stamp(q)
#define glGetQueryObjectui64v(q, what, o) es_answer(q, (uint64_t *)(o))
#define glDrawBuffer(b) do { GLenum one_ = (b); glDrawBuffers(1, &one_); } while (0)
#endif
// What goes to the graphics chip, counted for `--bench` and the performance test: calls that draw, the pieces in them, bytes for
// its buffers and for its pictures. Each step costs an addition. A call through a pointer of its own adds itself: see arena.c.
// `dry` leaves the drawing itself out, for measuring the rest where a processor would have to draw.
typedef struct { uint64_t draws, pieces, bytes, dots; int dry, watch; } Tally; // watch: see firsts.c
extern Tally hg_tally;
void hg_draw_begins(void); void hg_draw_ends(void); void hg_call_begins(void); void hg_call_ends(const char *what, int64_t much); // in firsts.c
#define WATCHED(draw) do { if (hg_tally.dry) break; if (hg_tally.watch) hg_draw_begins(); draw; if (hg_tally.watch) hg_draw_ends(); } while (0)
#define TIMED(call, what, much) do { if (hg_tally.watch) hg_call_begins(); call; if (hg_tally.watch) hg_call_ends(what, (int64_t)(much)); } while (0)
#if !defined(ES_ITSELF) && !defined(GL_ASK) && !defined(GL_PLAIN)
static inline void tally_elements(GLenum m, GLsizei n, GLenum t, const void *p) { hg_tally.draws++; hg_tally.pieces++; WATCHED(glDrawElements(m, n, t, p)); }
static inline void tally_from(GLenum m, GLsizei n, GLenum t, const void *p, GLint b) { hg_tally.draws++; hg_tally.pieces++; WATCHED(glDrawElementsBaseVertex(m, n, t, p, b)); }
static inline void tally_arrays(GLenum m, GLint a, GLsizei n) { hg_tally.draws++; hg_tally.pieces++; WATCHED(glDrawArrays(m, a, n)); }
static inline void tally_many(GLenum m, GLint a, GLsizei n, GLsizei k) { hg_tally.draws++; hg_tally.pieces++; WATCHED(glDrawArraysInstanced(m, a, n, k)); }
static inline void tally_data(GLenum t, GLsizeiptr n, const void *d, GLenum u) { if (d) hg_tally.bytes += (uint64_t)n; TIMED(glBufferData(t, n, d, u), "room for a buffer", n); }
static inline void tally_part(GLenum t, GLintptr at, GLsizeiptr n, const void *d) { hg_tally.bytes += (uint64_t)n; TIMED(glBufferSubData(t, at, n, d), "filling a buffer", n); }
static inline void tally_dots(GLenum t, GLint l, GLint x, GLint y, GLint z, GLsizei w, GLsizei h, GLsizei d, GLenum f, GLenum k, const void *p) { hg_tally.dots += (uint64_t)w * (uint64_t)h * (uint64_t)d; TIMED(glTexSubImage3D(t, l, x, y, z, w, h, d, f, k, p), "filling a picture", (int64_t)w * h * d); }
#undef glDrawElements
#undef glDrawElementsBaseVertex
#undef glDrawArrays
#undef glDrawArraysInstanced
#undef glBufferData
#undef glBufferSubData
#undef glTexSubImage3D
#define glDrawElements tally_elements
#define glDrawElementsBaseVertex tally_from
#define glDrawArrays tally_arrays
#define glDrawArraysInstanced tally_many
#define glBufferData tally_data
#define glBufferSubData tally_part
#define glTexSubImage3D tally_dots
#endif
// A build for looking into trouble (ASK=1 tools/phone/apk) asks after every single call whether it went well, and names the line.
void es_ask(const char *file, int line, const char *call);
#if defined(GL_ASK) && !defined(ES_ITSELF)
#include "gl_ask.h"
#endif
