// A slow disk for one program, for tests: every flush waits SLOW_DISK milliseconds first, and every rename, removal and new folder a
// fifteenth of that, as on a disk that is busy writing for others. It begins SLOW_DISK_FROM ms after the start. Programs it starts are not slowed.
//   cc -shared -fPIC -o slow_disk.so tools/slow_disk.c && LD_PRELOAD=$PWD/slow_disk.so SLOW_DISK=1500 .build/bloodcraft ...
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
static int64_t ms, from, born; static pid_t me;
static int64_t now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000 + t.tv_nsec / 1000000; }
__attribute__((constructor)) static void begin(void) { me = getpid(); const char *a = getenv("SLOW_DISK"), *b = getenv("SLOW_DISK_FROM"); ms = a ? atoll(a) : 0; from = b ? atoll(b) : 0; born = now(); unsetenv("LD_PRELOAD"); }
static void drag(const char *p, int64_t ms) { if (!ms || now() - born < from || !strncmp(p, "/dev", 4) || !strncmp(p, "/proc", 5)) return; struct timespec t = {ms / 1000, ms % 1000 * 1000000}; while (nanosleep(&t, &t)) {} }
#define REAL(f) static __typeof__(f) *r; if (!r) r = dlsym(RTLD_NEXT, #f)
// A flush on the main thread is one everybody waits for: each is told, with its file. Not one in a copy of the program, such
// as the one a server saves from: the server itself goes on meanwhile.
static void tell(int f) {
  if (!ms || now() - born < from || gettid() != me) return;
  char l[64], p[512]; snprintf(l, sizeof l, "/proc/self/fd/%d", f); ssize_t n = readlink(l, p, sizeof p - 1); p[n > 0 ? n : 0] = 0; dprintf(2, "main loop flushed %s\n", p);
}
int fsync(int f) { REAL(fsync); tell(f); drag("", ms); return r(f); }
int fdatasync(int f) { REAL(fdatasync); tell(f); drag("", ms); return r(f); }
int rename(const char *a, const char *b) { REAL(rename); drag(b, ms / 15); return r(a, b); }
int mkdir(const char *p, mode_t m) { REAL(mkdir); int x = r(p, m); if (!x) drag(p, ms / 15); return x; }    // one that is there already costs nothing
int unlink(const char *p) { REAL(unlink); drag(p, ms / 15); return r(p); }
