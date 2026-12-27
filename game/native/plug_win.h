// plug.c's way to run a plugin on Windows, which has neither signals nor the calls that switch stacks. It has fibers: a
// stack of its own for each plugin, entered and left by the game's thread. A crash there comes to `caught` before anything
// else sees it, and an endless loop is stopped by the watch, which holds the game's thread still for a moment and points it
// elsewhere. Either way the stack is never gone back to.
//
// What stays different from Linux: the thread is only ever moved while it is in the plugin's own code. In the middle of a
// call into Windows it may hold a lock the game needs too, so there the watch waits for it to come out, for at most
// STUCK_NS. A plugin that never comes out, or one that broke Windows' own memory, can't be left safely, and the game ends;
// the world is as it was last saved.
#pragma once
#define STUCK_NS 10000000000ll
static volatile HANDLE runner; static volatile int greedy; static volatile int inside; static volatile int64_t since; static volatile int lives; static void *volatile home;

static int64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ll + t.tv_nsec; }
static void leave(struct Plug *p, int32_t r) { p->result = r; inside = 0; SwitchToFiber(p->home); }
// Where a plugin's stack goes on after it was abandoned: nowhere.
static void gone(void) { struct Plug *p = cur; for (;;) leave(p, p->result); }
// Points a thread that is on the plugin's stack there. The stack's top is free to use: nothing below will run again.
static void divert(CONTEXT *c, struct Plug *p, int32_t why) { p->result = why; c->Rip = (DWORD64)gone; c->Rsp = (((DWORD64)p->top - 256) & ~15ull) - 8; c->EFlags &= ~0x400u; }

static LONG CALLBACK caught(EXCEPTION_POINTERS *e) {
  // Only what is wrong for certain. Others are how programs talk to debuggers, or are dealt with where they happen.
  if (!inside || !cur || GetCurrentThreadId() != cur->thread || GetCurrentFiber() != cur->fiber) return EXCEPTION_CONTINUE_SEARCH;
  switch (e->ExceptionRecord->ExceptionCode) {
  case EXCEPTION_ACCESS_VIOLATION: case EXCEPTION_ARRAY_BOUNDS_EXCEEDED: case EXCEPTION_BREAKPOINT: case EXCEPTION_DATATYPE_MISALIGNMENT: case EXCEPTION_FLT_DENORMAL_OPERAND:
  case EXCEPTION_FLT_DIVIDE_BY_ZERO: case EXCEPTION_FLT_INVALID_OPERATION: case EXCEPTION_FLT_OVERFLOW: case EXCEPTION_FLT_STACK_CHECK: case EXCEPTION_FLT_UNDERFLOW:
  case EXCEPTION_GUARD_PAGE: case EXCEPTION_ILLEGAL_INSTRUCTION: case EXCEPTION_IN_PAGE_ERROR: case EXCEPTION_INT_DIVIDE_BY_ZERO: case EXCEPTION_INT_OVERFLOW: case EXCEPTION_PRIV_INSTRUCTION:
  case EXCEPTION_STACK_OVERFLOW: divert(e->ContextRecord, cur, CRASHED); return EXCEPTION_CONTINUE_EXECUTION;
  default: return EXCEPTION_CONTINUE_SEARCH;
  }
}
static void on_abort(int s) { signal(s, on_abort); /* which holds for one time only */ if (inside && cur && GetCurrentThreadId() == cur->thread) for (;;) leave(cur, CRASHED); }

static unsigned __stdcall watch(void *x) {
  int64_t seen = 0; long had = 0; (void)x;
  for (;;) {
    struct timespec t = {0, lives ? 20000000 : 200000000}; nanosleep(&t, NULL); if (!inside) { seen = 0; continue; }
    int64_t s = since; if (s != seen) { seen = s; had = port_resident_mb(); }
    greedy = port_resident_mb() - had > MOST_MB; if (!inside || since != s || (!greedy && now_ns() - s <= SLOW_NS)) continue;
    // Looked at often, since a loop may be in and out of Windows all the time.
    for (int moved = 0; !moved && inside && since == s;) {
      HANDLE h = runner; CONTEXT c = {.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER}; if (SuspendThread(h) == (DWORD)-1) break;
      // Suspending is only asked for; this waits until it holds. Nothing in here may take a lock: the thread may have it.
      if (GetThreadContext(h, &c) && inside && since == s && cur && c.Rip >= cur->lo && c.Rip < cur->hi) { divert(&c, cur, greedy ? GREEDY : SLOW); moved = SetThreadContext(h, &c) != 0; }
      ResumeThread(h); if (moved) break;
      if (now_ns() - s > SLOW_NS + STUCK_NS) { fprintf(stderr, "A plugin has been stuck inside Windows for ten seconds and can't be stopped safely, so the game ends here. The world is as it was last saved.\n"); fflush(stderr); TerminateProcess(GetCurrentProcess(), 102); }
      Sleep(1);
    }
  }
  return 0;
}
static void guard(void) {
  static int done; static _Thread_local int here;
  if (!here) { here = 1; if (!IsThreadAFiber()) ConvertThreadToFiberEx(NULL, FIBER_FLAG_FLOAT_SWITCH); }
  if (done) return;
  done = 1; AddVectoredExceptionHandler(1, caught); signal(SIGABRT, on_abort); _set_abort_behavior(0, _WRITE_ABORT_MSG | _CALL_REPORTFAULT);
  HANDLE t = (HANDLE)_beginthreadex(NULL, 0, watch, NULL, 0, NULL); if (t) { SetThreadPriority(t, THREAD_PRIORITY_ABOVE_NORMAL); CloseHandle(t); }
}
static void CALLBACK body(void *x) {
  struct Plug *p = x; ULONG spare = 65536; char mark[512]; p->top = mark; SetThreadStackGuarantee(&spare);    // enough stack left to notice that it ran out
  for (;;) { int32_t v = p->event(p->ev, p->ev_n); leave(p, v == 7 ? DONE : TRAPPED); }
}
static int32_t enter(struct Plug *p) {
  static _Thread_local HANDLE me; guard();
  if (!me) { HANDLE h = NULL; DuplicateHandle(GetCurrentProcess(), GetCurrentThread(), GetCurrentProcess(), &h, THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_SET_CONTEXT | THREAD_QUERY_INFORMATION, FALSE, 0); me = h; }
  cur = p; runner = me; p->thread = GetCurrentThreadId(); p->home = GetCurrentFiber(); since = now_ns(); inside = 1; SwitchToFiber(p->fiber);
  inside = 0; cur = NULL; if (p->result == DONE || p->result == TRAPPED) p->busy = 0; return p->result;
}

// ---- loading ----
static size_t fail(uint8_t *err, size_t en) {
  wchar_t w[512]; char b[1024]; DWORD e = GetLastError(); if (!FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, NULL, e, 0, w, 512, NULL) || !WideCharToMultiByte(CP_UTF8, 0, w, -1, b, sizeof b, NULL, NULL)) snprintf(b, sizeof b, "Windows says %lu", e);
  size_t c = strcspn(b, "\r\n"); if (c > en) c = en; memcpy(err, b, c); return c;
}
static int load(struct Plug *p, const char *path, void (**bind)(uint64_t), uint8_t *err, size_t en, uint32_t *el) {
  wchar_t w[4200]; HMODULE h = port_wide(path, w, 4200) ? LoadLibraryExW(w, NULL, LOAD_LIBRARY_SEARCH_APPLICATION_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32) : NULL;
  if (!h) { *el = (uint32_t)fail(err, en); return 0; }
  *bind = (void (*)(uint64_t))GetProcAddress(h, "plugin_bind"); p->event = (int32_t (*)(B, size_t))GetProcAddress(h, "plugin_event"); p->why = (const char *(*)(void))GetProcAddress(h, "blood_last_trap_msg");
  if (*bind && p->event) p->fiber = CreateFiberEx(65536, STACK, FIBER_FLAG_FLOAT_SWITCH, body, p);
  if (!p->fiber) { static const char m[] = "not a plugin"; size_t c = sizeof m - 1 < en ? sizeof m - 1 : en; memcpy(err, m, c); *el = (uint32_t)c; FreeLibrary(h); return 0; }
  const IMAGE_NT_HEADERS *i = (const void *)((const char *)h + ((const IMAGE_DOS_HEADER *)h)->e_lfanew); p->lo = (uint64_t)h; p->hi = p->lo + i->OptionalHeader.SizeOfImage; p->dl = h; return 1;
}
// The library itself stays until the game ends: Blood asks Windows to call it when a thread ends, and takes that back never.
static void unload(struct Plug *p) { DeleteFiber(p->fiber); }

// ---- the compiler, and helpers ----
static int compiler(char *o, size_t n) {
  static const char *const at[][2] = {{"USERPROFILE", ".blood/bin/blood.exe"}, {"LOCALAPPDATA", "Programs/Blood/bin/blood.exe"}};
  for (int i = 0; i < 2; i++) { wchar_t name[32], w[2048]; char dir[4096]; swprintf(name, 32, L"%hs", at[i][0]); DWORD k = GetEnvironmentVariableW(name, w, 2048); if (k && k < 2048 && port_narrow(w, dir, sizeof dir)) { snprintf(o, n, "%s/%s", dir, at[i][1]); if (!access(o, X_OK)) return 1; } }
  return port_find("blood", ".exe", o, n);
}
// How long this thread has worked, in nanoseconds, waiting for its turn left out.
uint64_t hp_toil(void) {
  FILETIME a, b, k, u; if (!GetThreadTimes(GetCurrentThread(), &a, &b, &k, &u)) return 0;
  return ((((uint64_t)k.dwHighDateTime + u.dwHighDateTime) << 32) + k.dwLowDateTime + u.dwLowDateTime) * 100;
}
// Several games that are filmed by one clock are for Linux and the Mac. Here each keeps its own.
void hp_tempo_tell(double more) { (void)more; }
double hp_tempo_hear(double was, int32_t most) { (void)most; return was + 1.0 / 60; }
int32_t hp_compiler(void) { char p[8300]; return compiler(p, sizeof p); }
static uint32_t most_mb = 8192, most_secs = 600;
void hp_limits(uint32_t mb, uint32_t secs) { if (mb) most_mb = mb; if (secs) most_secs = secs; }
int32_t hp_build(B dir, size_t dn, B name, size_t nn, B so, size_t sn, B log, size_t ln, int32_t quick) {
  char d[4096], a[128], o[4096], l[4096], prog[8300]; cstr(d, sizeof d, dir, dn); cstr(a, sizeof a, name, nn); cstr(o, sizeof o, so, sn); cstr(l, sizeof l, log, ln);
  if (!compiler(prog, sizeof prog)) return NO_PROGRAM;
  char *v[] = {"blood", "build", a, "--emit", "cdylib", "-o", o, quick ? "--dev" : "--release", NULL}; int c = port_start(prog, v, NULL, 1, d, NULL, l, NULL, !quick);
  // A plugin that is hard to compile may not take the machine with it. Windows has no walls to put around the compiler.
  if (c) port_hold(c, most_mb, (int)most_secs);
  return c ? c : NO_PROGRAM;
}
int32_t hp_built(int32_t c) { int code; if (c == NO_PROGRAM) return 127; return port_over(c, &code) ? code : -1; }
// Elsewhere a companion or a music maker of the player's own is a line for the shell. Here it is a program and its
// arguments, since a Windows shell would read what people say in the game as commands. "$0" and "$1" mean what they do there.
int32_t hp_run(B dir, size_t dn, B args, size_t an, B env, size_t en, B log, size_t ln) {
  char d[4096], l[4096], prog[8300], *v[64], *e[16]; int n = 0, m = 0, gently = 0; cstr(d, sizeof d, dir, dn); cstr(l, sizeof l, log, ln);
  char *a = malloc(an + 1), *q = malloc(en + 1), *own[64]; int owns = 0; memcpy(a, args, an); a[an] = 0; memcpy(q, env, en); q[en] = 0;
  for (char *p = a; p && n < 63;) { v[n++] = p; p = strchr(p, 1); if (p) *p++ = 0; } v[n] = NULL;
  for (char *p = q; p && m < 15;) { if (*p) e[m++] = p; p = strchr(p, 1); if (p) *p++ = 0; } e[m] = NULL;
  char **w = v; if (n > 3 && !strcmp(w[0], "nice")) { gently = 1; w += 3; n -= 3; }
  if (n > 2 && !strcmp(w[0], "sh") && !strcmp(w[1], "-c")) {
    int k = 0; wchar_t line[8192], **t = MultiByteToWideChar(CP_UTF8, 0, w[2], -1, line, 8192) && line[0] ? CommandLineToArgvW(line, &k) : NULL;
    for (int i = 0; i < k && owns < 63; i++) { char *s = malloc(32768); if (!WideCharToMultiByte(CP_UTF8, 0, t[i], -1, s, 32768, NULL, NULL)) *s = 0; const char *is = !strcmp(s, "$0") && n > 3 ? w[3] : !strcmp(s, "$1") && n > 4 ? w[4] : NULL; if (is) { free(s); s = _strdup(is); } own[owns++] = s; }
    own[owns] = NULL; if (t) LocalFree(t); w = own; n = owns;
  }
  int c = 0; if (n) { size_t k = strlen(w[0]); if (strpbrk(w[0], "/\\") && k > 4) snprintf(prog, sizeof prog, "%s", w[0]); else if (!port_find(w[0], ".exe", prog, sizeof prog)) prog[0] = 0; if (prog[0]) c = port_start(prog, w, e, 1, d, NULL, l, NULL, gently); }
  if (!c) { int f = open(l, O_CREAT | O_TRUNC | O_WRONLY, 0600); if (f >= 0) { char t[256]; int k = snprintf(t, sizeof t, "could not run %.200s", n ? w[0] : "nothing"); (void)!write(f, t, (size_t)k); close(f); } c = NO_PROGRAM; }
  for (int i = 0; i < owns; i++) free(own[i]);
  free(a); free(q); return c;
}
void hp_stop(int32_t c) { if (c != NO_PROGRAM) port_end(c); }
void hp_end(int32_t c) { hp_stop(c); }
void hp_kill(int32_t c) { if (c > 0) hp_stop(c); }
