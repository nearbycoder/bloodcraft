// Holds a program's main loop up once, for tests: for HELD_MS milliseconds, right after it first heard from another machine
// (HELD_AFTER=recv), or in the turn after the one in which it first sent something to one (HELD_AFTER=send). Its other threads go on, as they do when a graphics
// driver takes seconds over a picture. Used by tools/held_up.py.
//   cc -shared -fPIC -o held_up.so tools/held_up.c && LD_PRELOAD=$PWD/held_up.so HELD_AFTER=send HELD_MS=13000 .build/bloodcraft ...
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
static long ms; static int sent; static const char *after = ""; static pid_t me;
__attribute__((constructor)) static void begin(void) { const char *a = getenv("HELD_MS"), *b = getenv("HELD_AFTER"); me = getpid(); ms = a ? atol(a) : 0; if (b) after = b; unsetenv("LD_PRELOAD"); }
static int far_off(int f) { struct sockaddr_storage a; socklen_t l = sizeof a; return gettid() == me && !getpeername(f, (void *)&a, &l) && (a.ss_family == AF_INET || a.ss_family == AF_INET6); }
static void hold(void) { struct timespec t = {ms / 1000, ms % 1000 * 1000000}; ms = 0; fprintf(stderr, "held up after %s\n", after); while (nanosleep(&t, &t)) {} }
#define REAL(f) static __typeof__(f) *r; if (!r) r = dlsym(RTLD_NEXT, #f)
ssize_t send(int f, const void *b, size_t n, int how) { REAL(send); ssize_t x = r(f, b, n, how); if (x > 0 && !strcmp(after, "send") && far_off(f)) sent = 1; return x; }
ssize_t recv(int f, void *b, size_t n, int how) { REAL(recv); if (ms && sent) hold(); ssize_t x = r(f, b, n, how); if (ms && x > 0 && !strcmp(after, "recv") && far_off(f)) hold(); return x; }
