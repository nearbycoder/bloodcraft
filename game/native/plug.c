// Loading, running and stopping plugins. A plugin sees the game through one small table: queue a
// command, ask a question, read a block, read a number. It never holds a pointer into the game.
//
// Each plugin runs on a stack of its own. When it asks something, it is set aside where it stands,
// the game answers in Blood with nothing borrowed, and the plugin carries on. The same stack is what
// lets a crash, a trap or an endless loop be abandoned without touching the game's.
#undef _FORTIFY_SOURCE // its longjmp check forbids leaving a stack, which is the point here
#define _GNU_SOURCE
#include <fcntl.h>
#include <setjmp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifndef _WIN32
#include <dlfcn.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/wait.h>
#ifndef __APPLE__
#include <link.h>
#include <ucontext.h>
#else
#include <mach-o/getsect.h>
#include <mach-o/loader.h>
#endif
#endif
#include "port.h"
#ifdef _WIN32
#include <shellapi.h>
#endif

typedef const uint8_t *B;
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }

enum { DONE, TRAPPED, SLOW, CRASHED, ASKING, GREEDY };
enum { STACK = 1 << 20, OUT_MOST = 1 << 20, SLOTS = 256, NUMBERS = 64, MOST_MB = 512 };
#define SLOW_NS 1000000000ll

struct Plug {
  void *dl; int32_t (*event)(B, size_t); const char *(*why)(void); int slot, busy;
#ifdef _WIN32
  void *fiber, *home, *top; DWORD thread;
#else
  uint8_t *stack; sigjmp_buf host, self; int begun;
#endif
  B ev; size_t ev_n; int32_t result;
  uint8_t *out; size_t out_n, out_cap; B ask; size_t ask_n; uint8_t *ans; size_t ans_n, ans_cap;
  uintptr_t lo, hi; int waits; // where its code lies, and how often it was let run on
};
static struct Plug *cur; // the plugin running this instant, if any
static const uint32_t *cells; static size_t cells_n; static const int32_t *slots; static const char *names; static size_t names_n;
static float stats[32]; static double mem[SLOTS][NUMBERS];

#ifdef _WIN32
enum { NO_PROGRAM = 1 << 20 }; // the number of a helper that could not be started
#include "plug_win.h"
#else
// ---- the watch ----
// A second thread looks at the clock, so an ordinary event costs no system call.
static volatile sig_atomic_t inside; static volatile int64_t since; static volatile int lives; static volatile pthread_t runner; static volatile sig_atomic_t greedy;
static int64_t now_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ll + t.tv_nsec; }
static void *watch(void *x) {
  int64_t seen = 0, did = 0; long had = 0; (void)x;
  for (;;) {
    struct timespec t = {0, lives ? 20000000 : 200000000}; nanosleep(&t, NULL); if (!inside) { seen = 0; continue; }
    int64_t s = since; if (s != seen) { seen = s; had = port_resident_mb(); did = port_worked_ns(runner); }
    greedy = port_resident_mb() - had > MOST_MB;
    if (inside && since == s && (greedy || port_worked_ns(runner) - did > SLOW_NS || now_ns() - s > 12 * SLOW_NS)) pthread_kill(runner, SIGALRM);
  }
  return NULL;
}
static uintptr_t pc_of(void *u) {
#if defined __APPLE__ && defined __aarch64__
  return (uintptr_t)__darwin_arm_thread_state64_get_pc(((ucontext_t *)u)->uc_mcontext->__ss);
#elif defined __APPLE__
  return (uintptr_t)((ucontext_t *)u)->uc_mcontext->__ss.__rip;
#elif defined __x86_64__
  return (uintptr_t)((ucontext_t *)u)->uc_mcontext.gregs[REG_RIP];
#elif defined __aarch64__
  return (uintptr_t)((ucontext_t *)u)->uc_mcontext.pc;
#else
  (void)u; return 0;
#endif
}
static const int ours[] = {SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGTRAP, SIGABRT, SIGALRM};
// abort() shuts every signal out before it raises its own. Left so, nothing could stop the next plugin.
static void hear(sigset_t *m) { for (size_t i = 0; i < sizeof ours / sizeof *ours; i++) sigdelset(m, ours[i]); }
// Out of a signal and back to the game. macOS counts a signal as being handled, on its stack, until the handler returns; jump
// out, and the next one lands on whatever stack is in use, such as the one a plugin just ran out of. So there it returns, to here.
#ifdef __APPLE__
static _Alignas(16) uint8_t ledge[16384];
static void back(void) { siglongjmp(cur->host, 1); }
static void out_of_it(void *at) { ucontext_t *u = at; hear(&u->uc_sigmask); arm_thread_state64_set_pc_fptr(u->uc_mcontext->__ss, back); arm_thread_state64_set_sp(u->uc_mcontext->__ss, ledge + sizeof ledge); }
#else
static void out_of_it(void *at) { (void)at; sigset_t m; pthread_sigmask(SIG_BLOCK, NULL, &m); hear(&m); pthread_sigmask(SIG_SETMASK, &m, NULL); siglongjmp(cur->host, 1); }
#endif
static void on_sig(int s, siginfo_t *i, void *at) {
  (void)i;
  if (s == SIGALRM && inside && cur && pthread_equal(pthread_self(), runner)) {
    // Sent for the call before this one, which came back just in time.
    if (!greedy && now_ns() - since <= SLOW_NS) return;
    // Leaving in the middle of malloc would hold its lock for good and stop the game, so it runs on
    // until its own code does. The watch asks again every 20 ms.
    uintptr_t pc = pc_of(at); if (pc && (pc < cur->lo || pc >= cur->hi) && cur->waits++ < 100) return;
  }
  if (inside && cur && pthread_equal(pthread_self(), runner)) { inside = 0; cur->result = s != SIGALRM ? CRASHED : greedy ? GREEDY : SLOW; out_of_it(at); return; }
  if (s == SIGALRM) return;
  signal(s, SIG_DFL); raise(s);
}
static void guard(void) {
  static int done; static _Thread_local int here;
  if (!here) { here = 1; stack_t st = {.ss_size = 65536}; st.ss_sp = malloc(st.ss_size); sigaltstack(&st, NULL); }
  if (done) return;
  done = 1;
  struct sigaction a = {0}; a.sa_sigaction = on_sig; a.sa_flags = SA_SIGINFO | SA_ONSTACK | SA_NODEFER | SA_RESTART;
  for (size_t i = 0; i < sizeof ours / sizeof *ours; i++) sigaction(ours[i], &a, NULL);
  pthread_t t; sigset_t all, old; sigfillset(&all); pthread_sigmask(SIG_SETMASK, &all, &old); if (!pthread_create(&t, NULL, watch, NULL)) pthread_detach(t); pthread_sigmask(SIG_SETMASK, &old, NULL);
}

// ---- switching stacks ----
static void leave(struct Plug *p, int32_t r) { inside = 0; p->result = r; if (!sigsetjmp(p->self, 0)) siglongjmp(p->host, 1); }
static void body(void) { struct Plug *p = cur; for (;;) { int32_t v = p->event(p->ev, p->ev_n); leave(p, v == 7 ? DONE : TRAPPED); } }
// Begins `body` on the plugin's own stack, and never comes back here.
#if defined(__APPLE__) || defined(__ANDROID__) // neither has makecontext
static void set_off(struct Plug *p) { __asm__ volatile("mov sp, %0\n mov x29, xzr\n mov x30, xzr\n br %1" : : "r"(p->stack + STACK), "r"(body)); __builtin_unreachable(); }
#elif defined(__EMSCRIPTEN__)
static void set_off(struct Plug *p) { (void)p; abort(); } // no plugin gets this far there
#else
static void set_off(struct Plug *p) { static _Thread_local ucontext_t at; getcontext(&at); at.uc_stack.ss_sp = p->stack; at.uc_stack.ss_size = STACK; at.uc_link = NULL; makecontext(&at, body, 0); setcontext(&at); }
#endif
static int32_t enter(struct Plug *p) {
  guard(); cur = p; runner = pthread_self(); since = now_ns();
  if (!sigsetjmp(p->host, 0)) {
    inside = 1;
    if (p->begun) siglongjmp(p->self, 1);
    p->begun = 1; set_off(p);
  }
  inside = 0; cur = NULL; if (p->result == DONE || p->result == TRAPPED) p->busy = 0; return p->result;
}
#ifdef __APPLE__
static void where_code(struct Plug *p) {
  Dl_info d; unsigned long n = 0; if (!dladdr((void *)p->event, &d)) return;
  uint8_t *at = getsectiondata((const struct mach_header_64 *)d.dli_fbase, "__TEXT", "__text", &n); if (at) { p->lo = (uintptr_t)at; p->hi = p->lo + n; }
}
#elif defined(__EMSCRIPTEN__)
static void where_code(struct Plug *p) { (void)p; }
#else
static int find_code(struct dl_phdr_info *i, size_t n, void *to) {
  struct Plug *p = to; uintptr_t lo = 0, hi = 0, at = (uintptr_t)p->event; (void)n;
  for (int k = 0; k < i->dlpi_phnum; k++) if (i->dlpi_phdr[k].p_type == PT_LOAD) { uintptr_t s = i->dlpi_addr + i->dlpi_phdr[k].p_vaddr, e = s + i->dlpi_phdr[k].p_memsz; if (!lo || s < lo) lo = s; if (e > hi) hi = e; }
  if (at < lo || at >= hi) return 0; p->lo = lo; p->hi = hi; return 1;
}
static void where_code(struct Plug *p) { dl_iterate_phdr(find_code, p); }
#endif
static int load(struct Plug *p, const char *path, void (**bind)(uint64_t), uint8_t *err, size_t en, uint32_t *el) {
#ifdef __EMSCRIPTEN__
  static const char why[] = "plugins don't run in a browser"; (void)path; *bind = NULL; *el = (uint32_t)(sizeof why - 1 < en ? sizeof why - 1 : en); memcpy(err, why, *el); if (!*bind) return 0;
#endif
  dlerror(); void *h = dlopen(path, RTLD_NOW | RTLD_LOCAL); *bind = h ? dlsym(h, "plugin_bind") : NULL; p->event = h ? dlsym(h, "plugin_event") : NULL;
  uint8_t *st = *bind && p->event ? mmap(NULL, STACK + 65536, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_STACK | MAP_NORESERVE, -1, 0) : MAP_FAILED;
  if (st == MAP_FAILED) { const char *m = dlerror(); if (!m) m = "not a plugin"; size_t c = strlen(m); if (c > en) c = en; memcpy(err, m, c); *el = (uint32_t)c; if (h) dlclose(h); return 0; }
  mprotect(st, 65536, PROT_NONE); p->dl = h; p->why = dlsym(h, "blood_last_trap_msg"); p->stack = st + 65536; where_code(p); return 1;
}
static void unload(struct Plug *p) { dlclose(p->dl); munmap(p->stack - 65536, STACK + 65536); }
#endif

// ---- what a plugin can call ----
static B p_ask(B q, size_t n, size_t *an) {
  struct Plug *p = cur; if (!p) { *an = 0; return NULL; }
  p->ask = q; p->ask_n = n; p->ans_n = 0; leave(p, ASKING); *an = p->ans_n; return p->ans;
}
static void p_send(B s, size_t n) {
  struct Plug *p = cur; size_t an; if (!p || n > 4096) return;
  if (p->out_n + n + 1 > OUT_MOST) p_ask(NULL, 0, &an); // full: let the game work through it
  if (p->out_n + n + 1 > p->out_cap) { p->out_cap = (p->out_n + n + 1) * 2; p->out = realloc(p->out, p->out_cap); }
  for (size_t i = 0; i < n; i++) p->out[p->out_n++] = s[i] == '\n' ? ' ' : s[i];
  p->out[p->out_n++] = '\n';
}
// Reads see the plugin's own commands: anything still queued runs first.
static void settle(void) { size_t n; if (cur && cur->out_n) p_ask(NULL, 0, &n); }
static int32_t p_block(int32_t x, int32_t y, int32_t z) {
  settle(); if (y < 0 || y > 127 || !cells) return 0;
  int32_t cx = x >> 4, cz = z >> 4; size_t h = (cx & 127) + (cz & 63) * 128;
  for (int k = 0; k < 12; k++) { // as World.find_far does
    const int32_t *s = slots + ((h + k * 521) & 8191) * 4; if (s[0] != cx || s[1] != cz || !s[2]) continue;
    size_t i = (size_t)s[3] * 32768 + (x & 15) + (z & 15) * 16 + y * 256; return i < cells_n ? cells[i] & 0xffff : 0;
  }
  return 0;
}
static int32_t p_id(B p, size_t n) {
  settle(); int32_t id = 0; const char *s = names, *e = names + names_n;
  while (s && s < e) { const char *q = memchr(s, '\n', e - s); if (!q) q = e; if ((size_t)(q - s) == n && !memcmp(s, p, n)) return id; id++; s = q + 1; }
  return -1;
}
static float p_stat(uint32_t i) { return i < 32 ? stats[i] : 0; }
static double p_load(uint32_t i) { return i < NUMBERS && cur ? mem[cur->slot][i] : 0; }
static void p_store(uint32_t i, double v) { if (i < NUMBERS && cur) mem[cur->slot][i] = v; }
static int32_t *traits; static size_t traits_n, traits_cap;
static int32_t p_trait(int32_t id) { settle(); return id >= 0 && (size_t)id < traits_n ? traits[id] : 0; }
static const void *table[] = {p_send, p_block, p_id, p_stat, p_load, p_store, p_ask, p_trait};

// ---- what the game calls ----
uint64_t hp_open(B path, size_t n, uint32_t slot, uint8_t *err, size_t en, uint32_t *el) {
  char b[4096]; void (*bind)(uint64_t); guard(); *el = 0; if (slot >= SLOTS) { static const char m[] = "not a plugin"; size_t c = sizeof m - 1 < en ? sizeof m - 1 : en; memcpy(err, m, c); *el = (uint32_t)c; return 0; }
  struct Plug *p = calloc(1, sizeof *p); if (!load(p, cstr(b, sizeof b, path, n), &bind, err, en, el)) { free(p); return 0; }
  p->slot = (int)slot; bind((uint64_t)table); lives++; return (uint64_t)p;
}
// Only for a plugin that is not in the middle of something. One that crashed is left where it lies.
void hp_close(uint64_t h) { struct Plug *p = (void *)h; if (!p || p->busy) return; unload(p); free(p->out); free(p->ans); free(p); lives--; }
int32_t hp_busy(uint64_t h) { return h && ((struct Plug *)h)->busy; }
void hp_view(const uint32_t *c, size_t cn, const int32_t *s, size_t sn, B nm, size_t nn, const float *st, size_t stn) {
  cells = sn >= 16384 ? c : NULL; cells_n = cn; slots = s; names = (const char *)nm; names_n = nn; for (size_t i = 0; i < 32; i++) stats[i] = i < stn ? st[i] : 0;
}
void hp_traits(const int32_t *t, size_t n) { if (n > traits_cap) { traits_cap = n * 2; traits = realloc(traits, traits_cap * 4); } if (n) memcpy(traits, t, n * 4); traits_n = n; }
// 0 finished, 1 trapped, 2 took over a second, 3 crashed, 4 has a question, 5 took too much memory
int32_t hp_event(uint64_t h, B e, size_t n) {
  struct Plug *p = (void *)h; if (p->busy) return CRASHED;
  p->busy = 1; p->waits = 0; p->ev = e; p->ev_n = n; p->out_n = 0; return enter(p);
}
int32_t hp_question(uint64_t h, uint8_t *o, size_t n) { struct Plug *p = (void *)h; if (p->ask_n > n) return -(int32_t)p->ask_n; if (p->ask_n) memcpy(o, p->ask, p->ask_n); return (int32_t)p->ask_n; }
int32_t hp_answer(uint64_t h, B a, size_t n) {
  struct Plug *p = (void *)h; if (n > p->ans_cap) { p->ans_cap = n * 2; p->ans = realloc(p->ans, p->ans_cap); }
  if (n) memcpy(p->ans, a, n);
  p->ans_n = n; return enter(p);
}
int32_t hp_drain(uint64_t h, uint8_t *o, size_t n) { struct Plug *p = (void *)h; if (p->out_n > n) return -(int32_t)p->out_n; size_t c = p->out_n; if (c) memcpy(o, p->out, c); p->out_n = 0; return (int32_t)c; }
int32_t hp_reason(uint64_t h, uint8_t *o, size_t n) { struct Plug *p = (void *)h; const char *m = p->why ? p->why() : NULL; size_t c = m ? strlen(m) : 0; if (c > n) c = n; if (c) memcpy(o, m, c); return (int32_t)c; }
void hp_numbers(uint32_t slot, double *v, size_t n, int32_t put) { if (slot < SLOTS && n >= NUMBERS) { if (put) memcpy(mem[slot], v, sizeof mem[slot]); else memcpy(v, mem[slot], sizeof mem[slot]); } }

int64_t hp_clock(void) { return (int64_t)time(NULL); }

#ifndef _WIN32 // which has these in plug_win.h
// A helper and all it starts are one group, so they can be stopped together. The game makes the group as well as the helper:
// on a busy machine the helper may not have run at all yet when it is told to stop, and the signal would reach nobody.
static pid_t grouped(pid_t p) { if (p > 0) setpgid(p, p); return p; }
// One clock for several games: how long the one that films has played, in a small file they all map.
static volatile double *tempo_at(void) {
  static volatile double *at; static int tried; if (tried) return at;
  tried = 1; const char *p = getenv("BLOODCRAFT_TEMPO"); int f = p ? open(p, O_RDWR | O_CLOEXEC) : -1; if (f < 0) return NULL;
  void *m = mmap(NULL, sizeof(double), PROT_READ | PROT_WRITE, MAP_SHARED, f, 0); if (m != MAP_FAILED) at = m;
  close(f); return at;
}
void hp_tempo_tell(double more) { volatile double *t = tempo_at(); if (t) *t += more; }
double hp_tempo_hear(double was, int32_t most) {
  volatile double *t = tempo_at(); if (!t) return was + 1.0 / 60; if (*t == 0) return 0;
  for (int i = 0; i < most && *t <= was; i++) { struct timespec s = {0, 1000000}; nanosleep(&s, NULL); }
  return *t;
}

int hp_confine(const char *home); // confine.c
size_t ha_path(char *to, size_t room); // agents/native/find.c: a game opened from an icon has a short PATH, so everything looks in one place

// In a new process: keeps nothing of ours (no sockets, no window, no save file) and ends when the
// game does, however it ends.
// Being stopped must work from the first moment, while the game's own signal handlers still stand here:
// so signals wait from before the fork until the child has let go of those.
static pid_t split(void) {
  sigset_t all, was; sigfillset(&all); pthread_sigmask(SIG_BLOCK, &all, &was); pid_t p = fork();
  if (!p) for (int s = 1; s < 32; s++) signal(s, SIG_DFL);
  if (p) pthread_sigmask(SIG_SETMASK, &was, NULL);
  return p;
}
static void shed(const char *dir, const char *log, pid_t game) {
  setpgid(0, 0); port_tie(game);
  int fd = open(log, O_CREAT | O_TRUNC | O_WRONLY | O_NOFOLLOW, 0600), in = open("/dev/null", O_RDWR);
  dup2(in, 0); dup2(fd < 0 ? in : fd, 1); dup2(fd < 0 ? in : fd, 2);
  port_close_from(3);
  struct rlimit core = {0, 0}; setrlimit(RLIMIT_CORE, &core); sigset_t none; sigemptyset(&none); sigprocmask(SIG_SETMASK, &none, NULL);
  if (chdir(dir)) _exit(126);
}

// Runs `blood build` beside the game, so a slow compile never drops a frame. `quick` skips the optimizer.
void limit_child(void); void watch_child(pid_t p, const char *log); void check_child(pid_t p); void forget_child(pid_t p, int killed); // limits.c
int32_t hp_build(B dir, size_t dn, B name, size_t nn, B so, size_t sn, B log, size_t ln, int32_t quick) {
  char d[4096], a[128], o[4096], l[4096], np[36864], all[32768]; cstr(d, sizeof d, dir, dn); cstr(a, sizeof a, name, nn); cstr(o, sizeof o, so, sn); cstr(l, sizeof l, log, ln);
  const char *home = getenv("HOME"); ha_path(all, sizeof all); snprintf(np, sizeof np, "%s/.blood/bin:%s", home ? home : "", all);
  pid_t us = getpid(), p = split(); if (p) { watch_child(p, l); return grouped(p); }
  shed(d, l, us); limit_child(); if (!quick) setpriority(PRIO_PROCESS, 0, 10);
  setenv("PATH", np, 1);
  // A plugin that is hard to compile may not take the machine with it, nor look around in it.
  if (!hp_confine(home)) dprintf(2, "note: this kernel can't wall off a build\n");
  execlp("blood", "blood", "build", a, "--emit", "cdylib", "-o", o, quick ? "--dev" : "--release", (char *)0); dprintf(2, "error: there is no Blood compiler here, so this plugin can't be built. docs/SERVER.md says how to add one\n"); _exit(127);
}
// Whether hp_build has a compiler to run.
int32_t hp_compiler(void) {
  const char *home = getenv("HOME"); char f[36864], path[32768]; ha_path(path, sizeof path);
  snprintf(f, sizeof f, "%s/.blood/bin/blood", home ? home : ""); if (!access(f, X_OK)) return 1;
  for (const char *p = path; p && *p;) { size_t n = strcspn(p, ":"); snprintf(f, sizeof f, "%.*s/blood", (int)n, p); if (n && !access(f, X_OK)) return 1; p += n; if (*p) p++; }
  return 0;
}
uint64_t hp_toil(void) { return (uint64_t)port_worked_ns(pthread_self()); }
// -1 still running, otherwise the exit code
int32_t hp_built(int32_t pid) { if (pid <= 0) return 253; int s = 0; check_child(pid); pid_t r = waitpid(pid, &s, WNOHANG); if (r == 0) return -1; forget_child(pid, r > 0 && WIFSIGNALED(s)); return r < 0 ? 255 : WIFEXITED(s) ? WEXITSTATUS(s) : 254; }

// Starts a helper program with its output in a file. `args` are separated by byte 1.
int32_t hp_run(B dir, size_t dn, B args, size_t an, B env, size_t en, B log, size_t ln) {
  char d[4096], l[4096], *v[64], *e[16]; int n = 0, m = 0; cstr(d, sizeof d, dir, dn); cstr(l, sizeof l, log, ln);
  char *a = malloc(an + 1), *q = malloc(en + 1); memcpy(a, args, an); a[an] = 0; memcpy(q, env, en); q[en] = 0;
  for (char *p = a; p && n < 63;) { v[n++] = p; p = strchr(p, 1); if (p) *p++ = 0; } v[n] = NULL;
  for (char *p = q; p && m < 15;) { e[m++] = p; p = strchr(p, 1); if (p) *p++ = 0; }
  pid_t us = getpid(), p = split(); if (p) { free(a); free(q); return grouped(p); }
  shed(d, l, us);
  for (int i = 0; i < m; i++) if (e[i][0]) putenv(e[i]);
  execvp(v[0], v); dprintf(2, "could not run %s", v[0]); _exit(127);
}
void hp_stop(int32_t pid) { if (pid > 0 && kill(-pid, SIGTERM)) kill(pid, SIGTERM); }
// For one that was asked to stop and may not have listened. Only before `hp_built` has said that it ended: until then the
// number can't belong to anybody else.
void hp_end(int32_t pid) { if (pid > 0) { kill(-pid, SIGKILL); waitpid(pid, NULL, WNOHANG); } }
#endif
