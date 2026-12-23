// Measuring help for `--bench`: how long this process has lived, what draws, and waiting for the GPU.
#define _GNU_SOURCE
#include <SDL3/SDL.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include "gl.h"
#include "port.h"
#ifdef __APPLE__
#include <pthread/qos.h>
#include <sys/sysctl.h>
#endif
#if defined(__x86_64__) || defined(__i386__)
#include <cpuid.h>
#endif

// What the calling thread is for: 0 draws, 1 makes what somebody waits for now, 2 makes land. An Apple chip has fast and slow cores and goes
// by this in choosing one; a thread that says nothing may end up on a slow one. Other systems see for themselves who is busy.
void hf_role(int32_t who) {
#ifdef __APPLE__
  static int off = -1; if (off < 0) { const char *t = SDL_getenv("BLOODCRAFT_ROLES"); off = t && *t == '0'; } // to compare
  if (off) return;
  pthread_set_qos_class_self_np(who == 2 ? QOS_CLASS_USER_INITIATED : QOS_CLASS_USER_INTERACTIVE, 0);
#else
  (void)who;
#endif
}

Tally hg_tally;
// Draw calls, pieces in them, bytes sent for buffers and pixels sent for pictures, since the start.
void hf_tally(uint64_t *o, size_t n) { if (n >= 4) { o[0] = hg_tally.draws; o[1] = hg_tally.pieces; o[2] = hg_tally.bytes; o[3] = hg_tally.dots; } }
void hf_dry(void) { hg_tally.dry = 1; }
// Whether somebody reads what is printed as it comes.
int32_t hf_watched(void) {
#ifdef _WIN32
  return _isatty(2) != 0;
#else
  return isatty(2) == 1;
#endif
}

static uint64_t clock_ns(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
static uint64_t born; __attribute__((constructor)) static void birth(void) { born = clock_ns(); }
uint64_t hf_age(void) { return clock_ns() - born; }
// Time this thread really ran, which other programs can't inflate.
uint64_t hf_cpu(void) { struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
// Instructions this thread has run: the one measure that a busy machine leaves alone.
#ifdef __linux__
#include <linux/perf_event.h>
#include <sys/syscall.h>
uint64_t hf_steps(void) {
  static int fd = -2; uint64_t n = 0;
  if (fd == -2) {
    struct perf_event_attr a = {.type = PERF_TYPE_HARDWARE, .size = sizeof a, .config = PERF_COUNT_HW_INSTRUCTIONS, .exclude_kernel = 1, .exclude_hv = 1};
    fd = (int)syscall(SYS_perf_event_open, &a, 0, -1, -1, 0);
  }
  return fd >= 0 && read(fd, &n, sizeof n) == (ssize_t)sizeof n ? n : 0;
}
#else
uint64_t hf_steps(void) { return 0; }
#endif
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

// What this computer is, a name and a value to a line. Nothing in it says whose it is.
#ifdef __APPLE__
static int ask(const char *name, char *o, size_t n) { size_t k = n; if (sysctlbyname(name, o, &k, NULL, 0)) { o[0] = 0; return 0; } o[n - 1] = 0; return 1; }
static int count(const char *name) { int v = 0; size_t k = sizeof v; return sysctlbyname(name, &v, &k, NULL, 0) ? 0 : v; }
#endif
static void chip(char *o, size_t n) {
  o[0] = 0;
#if defined(__x86_64__) || defined(__i386__)
  unsigned v[12] = {0}, top = __get_cpuid_max(0x80000000u, NULL);
  if (top >= 0x80000004u) { for (unsigned i = 0; i < 3; i++) __get_cpuid(0x80000002u + i, v + i * 4, v + i * 4 + 1, v + i * 4 + 2, v + i * 4 + 3); char b[49]; memcpy(b, v, 48); b[48] = 0; char *p = b; while (*p == ' ') p++; size_t k = strlen(p); while (k && p[k - 1] == ' ') p[--k] = 0; SDL_strlcpy(o, p, n); }
#endif
#ifdef __APPLE__
  if (!o[0]) ask("machdep.cpu.brand_string", o, n);
#endif
}
int32_t hf_machine(uint8_t *out, size_t n) {
  char *o = (char *)out, name[96] = "", cpu[96], cores[96], version[64] = ""; int k = SDL_GetNumLogicalCPUCores(), left = -1; if (n < 600) return 0;
  chip(cpu, sizeof cpu); SDL_snprintf(cores, sizeof cores, "%d", k);
#ifdef __APPLE__
  ask("hw.model", name, sizeof name); ask("kern.osproductversion", version, sizeof version);
  int fast = count("hw.perflevel0.physicalcpu"), slow = count("hw.perflevel1.physicalcpu"); if (fast && slow) SDL_snprintf(cores, sizeof cores, "%d fast and %d slow", fast, slow);
#endif
  SDL_PowerState p = SDL_GetPowerInfo(NULL, &left); const char *power = p == SDL_POWERSTATE_ON_BATTERY ? "battery" : p == SDL_POWERSTATE_CHARGING || p == SDL_POWERSTATE_CHARGED ? "plugged in" : "mains";
  int at = SDL_snprintf(o, n, "system %s%s%s\nmodel %s\nchip %s\ncores %s\nmemory %d\npower %s\n", SDL_GetPlatform(), version[0] ? " " : "", version, name, cpu, cores, (SDL_GetSystemRAM() + 512) / 1024, power);
  return at < (int)n ? at : (int)n - 1;
}
