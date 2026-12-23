// Shader programs. Making one takes a graphics driver anything from a millisecond to half a second, and the game has
// about a hundred, so `hg_program` only takes the text and answers a number. The work is done behind the pictures: on
// threads of ours on Linux and on a Mac, side by side in the driver's own where it has good ones, else a little each frame
// (hg_brew). Whoever draws with a program before it is there waits for it, and that is counted: once somebody plays, it
// should never happen. Everything but `worker` runs on the main thread.
#define GL_SILENCE_DEPRECATION
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gl.h"
#if defined(__APPLE__) && !PHONE
#include <OpenGL/OpenGL.h>
#endif

#ifndef GL_COMPLETION_STATUS_KHR
#define GL_COMPLETION_STATUS_KHR 0x91B1
#endif
void hg_wire_up(uint32_t p); void hg_zeros(void); // in gfx.c
int hs_stamping(void); void hs_stamp(const uint8_t *s, size_t sn); // in slow.c

enum { MOST = 256, LATER = 1 << 24 }; // from LATER on: nobody asked for it yet
// WAITS has its text and nothing else. AWAY is with the driver or our thread. BACK came from our thread, and `ok` says how it
// went. BAD didn't compile; it keeps its place until it is freed, so that drawing with it draws nothing.
// `gone`: freed while our thread was busy with it.
enum { NONE, WAITS, AWAY, BACK, BAD };
typedef struct { GLuint p, s[2]; char *text[2]; int state, no, ok, gone; Uint64 begun; char why[1600]; } Job;
static Job job[MOST]; static int open, made, stalls, side = -1; static Uint64 stalled, rest_until; // open: places in use
static char wrong[1600]; // the first thing that went wrong since hg_calm

// ---- our own threads, each with a context that shares everything with the game's ----
enum { HANDS = 3 };
#if defined(__APPLE__) && !PHONE
typedef CGLContextObj Room;
static Room open_room(void) { Room r = NULL; CGLContextObj c = CGLGetCurrentContext(); return c && !CGLCreateContext(CGLGetPixelFormat(c), c, &r) ? r : NULL; }
static int take_up(Room r) { return !CGLSetCurrentContext(r); }
static void lay_down(void) { CGLSetCurrentContext(NULL); }
#else
// Each needs a window of its own, though it never draws in it: without one some drivers say yes and do nothing.
typedef struct { SDL_Window *w; SDL_GLContext c; } Desk; typedef Desk *Room;
static Room open_room(void) {
  SDL_Window *w = SDL_GL_GetCurrentWindow(); SDL_GLContext c = SDL_GL_GetCurrentContext(); Room r = calloc(1, sizeof *r); if (!w || !c || !r) { free(r); return NULL; }
  if ((r->w = SDL_CreateWindow("", 16, 16, SDL_WINDOW_OPENGL | SDL_WINDOW_HIDDEN))) {
    SDL_GL_SetAttribute(SDL_GL_SHARE_WITH_CURRENT_CONTEXT, 1); r->c = SDL_GL_CreateContext(r->w); SDL_GL_SetAttribute(SDL_GL_SHARE_WITH_CURRENT_CONTEXT, 0); SDL_GL_MakeCurrent(w, c);
  }
  if (r->c) return r;
  if (r->w) SDL_DestroyWindow(r->w);
  free(r); return NULL;
}
static int take_up(Room r) { return SDL_GL_MakeCurrent(r->w, r->c) && glGetString(GL_VERSION); }
static void lay_down(void) { SDL_GL_MakeCurrent(NULL, NULL); }
#endif
// `left`: it went, having had nothing to do (1), or because it couldn't take up its context (2).
typedef struct { SDL_Thread *t; Room room; int left; } Hand;
static SDL_Mutex *lock; static SDL_Condition *news; static Hand hand[HANDS]; static int stop, most_hands = 1;

static void set_out(Job *j) {
  for (int k = 0; k < 2; k++) {
    const char *t = j->text[k]; GLuint s = j->s[k] = glCreateShader(k ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER);
    glShaderSource(s, 1, &t, NULL); glCompileShader(s); glAttachShader(j->p, s);
  }
  glLinkProgram(j->p);
}
// Asks how it went, which waits until it is done. 1 when it can be drawn with.
static int judge(Job *j) {
  GLint ok = 0; glGetProgramiv(j->p, GL_LINK_STATUS, &ok);
  if (!ok) {
    for (int k = 0; k < 2 && !j->why[0]; k++) { GLint fine; glGetShaderiv(j->s[k], GL_COMPILE_STATUS, &fine); if (!fine) { glGetShaderInfoLog(j->s[k], sizeof j->why, NULL, j->why); if (!j->why[0]) strcpy(j->why, "it does not compile"); } }
    if (!j->why[0]) glGetProgramInfoLog(j->p, sizeof j->why, NULL, j->why);
    if (!j->why[0]) strcpy(j->why, "it does not link");
  }
  for (int k = 0; k < 2; k++) { glDetachShader(j->p, j->s[k]); glDeleteShader(j->s[k]); }
  if (ok) hg_wire_up(j->p);
  return ok;
}
static Job *next(void) { Job *b = NULL; for (int i = 0; i < MOST; i++) if (job[i].state == WAITS && (!b || job[i].no < b->no)) b = &job[i]; return b; }
// Apple's driver answers that a program is made and does most of the work when it first draws. So it draws here first: one
// dot nobody sees, with nothing bound but zeros where the shared values go. Not on Linux, where making is all there is to do
// and Mesa 26.2 fell over once in forty starts while two threads drew at once.
static int rehearsing;
static void set_stage(void) {
  static const float none[1024]; GLuint va, fb, t, b; glGenVertexArrays(1, &va); glBindVertexArray(va);
  glGenBuffers(1, &b); glBindBuffer(GL_UNIFORM_BUFFER, b); glBufferData(GL_UNIFORM_BUFFER, sizeof none, none, GL_STATIC_DRAW); glBindBufferBase(GL_UNIFORM_BUFFER, 0, b);
  glGenTextures(1, &t); glBindTexture(GL_TEXTURE_2D, t); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 1, 1, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
  glGenFramebuffers(1, &fb); glBindFramebuffer(GL_FRAMEBUFFER, fb); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t, 0);
  glBindTexture(GL_TEXTURE_2D, 0); glViewport(0, 0, 1, 1);
}
static void rehearse(GLuint p) {
  glUseProgram(p); glDrawArrays(GL_TRIANGLES, 0, 3); GLenum e = glGetError();
  if (e && hs_stamping()) { char b[64]; hs_stamp((const uint8_t *)b, (size_t)snprintf(b, sizeof b, "REFUSED 0x%x rehearsing %u", e, p)); }
}
static int SDLCALL worker(void *mine) {
  Hand *h = mine; int able = take_up(h->room); if (able && rehearsing) set_stage();
  SDL_LockMutex(lock);
  while (able && !stop) {
    Job *j = next();
    if (!j) { if (!SDL_WaitConditionTimeout(news, lock, 4000) && !next()) break; continue; }
    j->state = AWAY; SDL_UnlockMutex(lock);
    set_out(j); int ok = judge(j); if (ok && rehearsing) rehearse(j->p); glUseProgram(0); glFinish(); // the other context must find it whole
    SDL_LockMutex(lock); j->ok = ok; j->state = BACK; SDL_BroadcastCondition(news);
  }
  h->left = able ? 1 : 2; SDL_BroadcastCondition(news); SDL_UnlockMutex(lock); if (able) lay_down(); return 0;
}
// Whether anybody is there to do it. Call with the lock.
static int staffed(void) { for (int i = 0; i < HANDS; i++) if (hand[i].t && !hand[i].left) return 1; return 0; }
// Takes on one more if there is more to do than there are hands, one at a time since each costs a moment. Where none can work,
// all is done here from then on.
static void hire(void) {
  if (side != 1) return;
  int here = 0, todo = 0; Hand *h = NULL;
  SDL_LockMutex(lock);
  for (int i = 0; i < MOST; i++) todo += job[i].state == WAITS || job[i].state == AWAY;
  for (int i = 0; i < most_hands; i++) { if (hand[i].t && hand[i].left == 2) { most_hands = i; break; } if (hand[i].t && !hand[i].left) here++; else if (!h) h = &hand[i]; }
  SDL_UnlockMutex(lock);
  if (!most_hands) { side = 0; return; }
  if (!h || h >= hand + most_hands || here >= todo) return;
  if (h->t) { SDL_WaitThread(h->t, NULL); h->t = NULL; h->left = 0; }
  if (!h->room && !(h->room = open_room())) { if (h == hand) side = 0; else most_hands = (int)(h - hand); return; }
  SDL_PropertiesID p = SDL_CreateProperties(); SDL_SetPointerProperty(p, SDL_PROP_THREAD_CREATE_ENTRY_FUNCTION_POINTER, (void *)worker); SDL_SetPointerProperty(p, SDL_PROP_THREAD_CREATE_USERDATA_POINTER, h); SDL_SetStringProperty(p, SDL_PROP_THREAD_CREATE_NAME_STRING, "programs");
  SDL_SetNumberProperty(p, SDL_PROP_THREAD_CREATE_STACKSIZE_NUMBER, 8 << 20); // compilers go deep
  h->t = SDL_CreateThreadWithProperties(p); SDL_DestroyProperties(p); if (!h->t && h == hand) side = 0;
}
// How this driver is best asked: 1 on threads of ours, 2 many at once and it says when each is done, 0 one after another.
// Mesa offers the second, but whoever asks it anything waits for all that was begun before: for seconds, on a first start.
static void choose(void) {
  const char *e = SDL_getenv("BLOODCRAFT_PROGRAMS"); lock = SDL_CreateMutex(); news = SDL_CreateCondition();
#if defined(__APPLE__) && !PHONE
  side = rehearsing = 1;
#else
  const char *who = (const char *)glGetString(GL_VERSION);
  side = !PHONE && who && strstr(who, "Mesa") ? 1 : SDL_GL_ExtensionSupported("GL_KHR_parallel_shader_compile") || SDL_GL_ExtensionSupported("GL_ARB_parallel_shader_compile") ? 2 : 0;
#endif
  if (e && !strcmp(e, "rehearse")) side = rehearsing = 1;
  else if (e) side = !strcmp(e, "thread") ? 1 : !strcmp(e, "one") ? 0 : !strcmp(e, "driver") ? 2 : side;
  int n = SDL_GetNumLogicalCPUCores() / 3; most_hands = n < 1 ? 1 : n > HANDS ? HANDS : n;
}

// ---- the main thread's side ----
static char *whole(int fragment, const uint8_t *p, size_t n) {
  // The first line says the version, and what stands in for it depends on what draws.
  static const char first[] = "#version 330 core\n"; const size_t f = sizeof first - 1;
  while (n && (*p == ' ' || *p == '\n')) { p++; n--; }
  int here = n >= f && !memcmp(p, first, f); const char *head = here ? es_head(fragment) : ""; size_t h = strlen(head); if (here) { p += f; n -= f; }
  char *t = malloc(h + n + 1); if (!t) abort(); memcpy(t, head, h); memcpy(t + h, p, n); t[h + n] = 0; return t;
}
static void shut(void) { if (side == 1) SDL_LockMutex(lock); }
static void unshut(void) { if (side == 1) SDL_UnlockMutex(lock); }
static Job *find(GLuint p) { if (open && p) for (int i = 0; i < MOST; i++) if (job[i].state && job[i].p == p) return &job[i]; return NULL; }
static void clear(Job *j) { shut(); j->state = NONE; unshut(); open--; }
// It is done, for better or worse: said once.
static void close_up(Job *j, int ok) {
  if (j->gone) { for (int k = 0; k < 2; k++) { free(j->text[k]); j->text[k] = NULL; } glDeleteProgram(j->p); clear(j); return; }
  made++;
  if (hs_stamping()) { char b[96]; hs_stamp((const uint8_t *)b, (size_t)snprintf(b, sizeof b, "program %u after %.1f ms, %zu letters", j->p, (double)(SDL_GetTicksNS() - j->begun) / 1e6, strlen(j->text[0]) + strlen(j->text[1]))); }
  for (int k = 0; k < 2; k++) { free(j->text[k]); j->text[k] = NULL; }
  if (ok) { clear(j); return; }
  j->state = BAD; fprintf(stderr, "shader: %s\n", j->why); if (!wrong[0]) snprintf(wrong, sizeof wrong, "%s", j->why);
}
// 1 once it is there or never will be. `wait` stays until then.
static int come(Job *j, int wait) {
  if (j->state == BAD) return 1;
  if (side == 1) {
    SDL_LockMutex(lock);
    while (wait && staffed() && j->state != BACK) { if (j->state == WAITS) j->no = -1; SDL_WaitCondition(news, lock); } // whoever is waited for goes first
    int s = j->state; SDL_UnlockMutex(lock);
    if (s == BACK) { close_up(j, j->ok); return 1; }
    if (!wait) return 0;
  }
  if (j->state == WAITS) { if (!wait) return 0; shut(); j->state = AWAY; unshut(); set_out(j); }
  else if (!wait) { GLint done = 0; glGetProgramiv(j->p, GL_COMPLETION_STATUS_KHR, &done); if (!done) return 0; }
  close_up(j, judge(j)); return 1;
}
static void all_in(void) { for (int i = 0; open && i < MOST; i++) if (job[i].state) come(&job[i], 1); }
uint32_t hg_program(const uint8_t *v, size_t vn, const uint8_t *f, size_t fn) {
  static int no; if (side < 0) choose();
  hg_zeros(); if (open == MOST) all_in();
  int i = 0; while (i < MOST && job[i].state) i++; if (i == MOST) return 0;
  Job *j = &job[i]; char *a = whole(0, v, vn), *b = whole(1, f, fn); open++;
  shut(); memset(j, 0, sizeof *j); j->p = glCreateProgram(); j->text[0] = a; j->text[1] = b; j->no = no++; j->begun = SDL_GetTicksNS(); j->state = WAITS; unshut();
  if (side == 1) { hire(); SDL_LockMutex(lock); SDL_BroadcastCondition(news); SDL_UnlockMutex(lock); }
  return j->p;
}
// A frame's share of the work, about `ms` of it. Answers how many are still to come.
int32_t hg_brew(float ms, int32_t all) {
  if (!open) return 0;
  Uint64 t0 = SDL_GetTicksNS(), most = (Uint64)(ms * 1e6f); int left = 0;
  if (side == 1) hire(); // it may have left in the meantime
  else for (Job *j; SDL_GetTicksNS() - t0 < most && (j = next()) && (all || j->no < LATER);) {
    if (side == 2) { j->state = AWAY; set_out(j); continue; }
    // Here each one holds the frame up, so other frames pass between two long ones.
    Uint64 a = SDL_GetTicksNS(); if (a < rest_until && ms < 20.0f) break; // with that much time given, nothing moves that could stutter
    come(j, 1); a = SDL_GetTicksNS() - a; if (a > 8000000) rest_until = SDL_GetTicksNS() + a / 2;
  }
  for (int i = 0; i < MOST; i++) if (job[i].state && job[i].state != BAD && (all || job[i].no < LATER) && (SDL_GetTicksNS() - t0 > most + 2000000 || !come(&job[i], 0))) left++;
  return left;
}
// Puts one off until there is nothing better to do, or brings it back. Whoever draws with it needn't care.
void hg_later(uint32_t p, int32_t now) { Job *j = find(p); if (!j) return; shut(); if (j->no >= 0) j->no = now ? j->no & (LATER - 1) : j->no | LATER; unshut(); }
// Whether nobody would have to wait for it. That goes for one that will never be there too: hg_fault says why.
// Where every picture has to be whole, as for a single one, asking waits.
static int patient;
void hg_patient(int32_t on) { patient = on; }
int32_t hg_ready(uint32_t p) { Job *j = find(p); if (patient && j && j->state != BAD) { come(j, 1); j = find(p); } return !j || j->state == BAD; }
int32_t hg_fault(uint32_t p, uint8_t *o, size_t n) { Job *j = find(p); if (!j || j->state != BAD) return 0; size_t c = strlen(j->why); if (c > n) c = n; memcpy(o, j->why, c); return (int32_t)c; }
// Called with a program somebody is about to draw with. Answers it, or 0 for one that did not compile.
uint32_t hg_there(uint32_t p) {
  Job *j = find(p); if (!j) return p;
  if (j->state != BAD) {
    Uint64 t = SDL_GetTicksNS(); come(j, 1); t = SDL_GetTicksNS() - t; stalls++; stalled += t;
    if (hs_stamping()) { char b[80]; int l = snprintf(b, sizeof b, "WAITED %.1f ms for program %u", t / 1e6, p); hs_stamp((const uint8_t *)b, (size_t)l); }
  }
  return find(p) ? 0 : p;
}
void hg_calm(void) { wrong[0] = 0; }
int32_t hg_trouble(uint8_t *o, size_t n) { all_in(); size_t c = strlen(wrong); if (c > n) c = n; memcpy(o, wrong, c); return (int32_t)c; }
extern void hg_forget(void); // in host.c
void hg_program_free(uint32_t p) {
  Job *j = find(p);
  if (j) {
    shut(); int s = j->state; if (s == WAITS) j->state = BAD; unshut(); // so that our threads leave it alone
    if (side == 1 && s == AWAY) { j->gone = 1; return; }
    if (s == AWAY) for (int k = 0; k < 2; k++) glDeleteShader(j->s[k]);
    for (int k = 0; k < 2; k++) { free(j->text[k]); j->text[k] = NULL; } clear(j);
  }
  if (p) glDeleteProgram(p);
  hg_forget();
}
// How many were made, how many of them somebody had to wait for, the milliseconds that took, how many are to come, and who makes them, as `side` has it.
void hg_brewed(float *o, size_t n) { int left = 0; for (int i = 0; i < MOST; i++) left += job[i].state && job[i].state != BAD; float v[5] = {(float)made, (float)stalls, (float)stalled / 1e6f, (float)left, (float)side}; for (size_t i = 0; i < n && i < 5; i++) o[i] = v[i]; }
// Before the window goes.
void hg_last(void) {
  if (!lock) return;
  SDL_LockMutex(lock); stop = 1; SDL_BroadcastCondition(news); SDL_UnlockMutex(lock);
  for (int i = 0; i < HANDS; i++) if (hand[i].t) { SDL_WaitThread(hand[i].t, NULL); hand[i].t = NULL; }
}
