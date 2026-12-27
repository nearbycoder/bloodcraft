// Which part of a turn took so long. The main loop says where it is with hs_lap; a turn that takes longer than
// BLOODCRAFT_SLOW milliseconds is written to stderr with its parts, and with what the time went on: computing,
// waiting for a core others had, or standing still for a disk, a lock or another program. Off, a lap is one test.
// BLOODCRAFT_PIECES=2 besides counts what each part computed, in every turn, and says at the end how often it was over 2 ms
// and what the longest was, and which parts made a turn over 6 ms: a busy machine blurs that little, since only what this thread itself ran is counted.
// BLOODCRAFT_STALL="FILE" besides holds the loop up for as many seconds as FILE says once it is there, and removes it,
// to see what everything else does meanwhile.
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "port.h"

enum { PARTS = 48 };
static int on = -1; static const char *stall; static int64_t most, begun, last, cpu0, queue0, first, worst, turns, slow; static char worst_at[24];
static struct { char name[24]; int64_t ns, ran, now, sum, top, over; } part[PARTS]; static int n;
static int64_t piece, ran_at; static int32_t *whole; static int wholes, room;    // microseconds each turn computed
static int64_t at(clockid_t c) { struct timespec t; clock_gettime(c, &t); return t.tv_sec * 1000000000ll + t.tv_nsec; }
// Nanoseconds this thread was ready to run and had no core.
static int64_t queued(void) {
  static int f = -2; char b[96]; if (f == -2) f = open("/proc/thread-self/schedstat", O_RDONLY | O_CLOEXEC); if (f < 0) return 0;
  ssize_t k = pread(f, b, sizeof b - 1, 0); if (k <= 0) return 0; b[k] = 0; char *p = strchr(b, ' '); return p ? atoll(p) : 0;
}
static void start(void) { const char *e = getenv("BLOODCRAFT_SLOW"); const char *q = getenv("BLOODCRAFT_PIECES"); piece = q ? (int64_t)(atof(q) * 1e6) : 0; most = e ? atoll(e) * 1000000 : piece ? INT64_MAX : 0; on = most > 0; stall = getenv("BLOODCRAFT_STALL"); first = at(CLOCK_MONOTONIC); }
// How starting and opening worlds goes, for BLOODCRAFT_START=1: each moment with the milliseconds since the program began
// and those this thread has worked. Off, a stamp is one test. `hs_stamping` is for C that says more than a name.
static int64_t born; __attribute__((constructor)) static void birth(void) { born = at(CLOCK_MONOTONIC); }
int hs_stamping(void) { static int told = -1; if (told < 0) told = getenv("BLOODCRAFT_START") != NULL; return told; }
void hs_stamp(const uint8_t *s, size_t sn) {
  if (!hs_stamping()) return;
  dprintf(2, "start: %8.1f ms, worked %7.1f: %.*s\n", (at(CLOCK_MONOTONIC) - born) / 1e6, at(CLOCK_THREAD_CPUTIME_ID) / 1e6, (int)sn, (const char *)s);
}
// The part called `s` just ended.
void hs_lap(const uint8_t *s, size_t sn) {
  if (on <= 0) return;
  int64_t t = at(CLOCK_MONOTONIC), d = t - last; last = t; if (sn > 23) sn = 23;
  int i = 0; while (i < n && (strncmp(part[i].name, (const char *)s, sn) || part[i].name[sn])) i++;
  if (i == PARTS) return;
  if (i == n) { memcpy(part[i].name, s, sn); part[i].name[sn] = 0; part[i].ns = part[i].ran = part[i].sum = part[i].top = part[i].over = 0; n++; }
  part[i].ns += d;
  if (piece) { int64_t c = at(CLOCK_THREAD_CPUTIME_ID); part[i].ran += c - ran_at; ran_at = c; }
}
// A turn of the loop called `s` begins, and the one before it is over.
void hs_turn(const uint8_t *s, size_t sn) {
  if (on < 0) start();
  if (!on) return;
  int64_t t = at(CLOCK_MONOTONIC), all = t - begun; turns++;
  if (begun && all > most) {
    int64_t cpu = at(CLOCK_THREAD_CPUTIME_ID) - cpu0, wait = queued() - queue0, still = all - cpu - wait; slow++;
    dprintf(2, "slow %.*s: %lld ms at %.1f s (computing %lld, no core %lld, waiting %lld):", (int)sn, (const char *)s, (long long)all / 1000000, (begun - first) / 1e9, (long long)cpu / 1000000, (long long)wait / 1000000, (long long)(still > 0 ? still : 0) / 1000000);
    for (int i = 0; i < n; i++) if (part[i].ns > all / 50) dprintf(2, " %s %lld", part[i].name, (long long)part[i].ns / 1000000);
    dprintf(2, "\n");
  }
  if (begun && all > worst) { worst = all; snprintf(worst_at, sizeof worst_at, "%.1f s", (begun - first) / 1e9); }
  if (piece) {
    int64_t sum = 0;
    for (int i = 0; i < n; i++) { int64_t c = part[i].now = strcmp(part[i].name, "show") ? part[i].ran : 0; part[i].ran = 0; sum += c; part[i].sum += c; part[i].over += c > piece; if (c > part[i].top) part[i].top = c; }
    if (wholes == room) { int32_t *w = realloc(whole, (room = room * 2 + 4096) * sizeof *w); if (w) whole = w; else room = wholes; }
    if (begun && wholes < room) whole[wholes++] = (int32_t)(sum / 1000);
    if (begun && sum > piece * 3) {
      dprintf(2, "computed %.1f ms at %.1f s:", sum / 1e6, (begun - first) / 1e9);
      for (int i = 0; i < n; i++) if (part[i].now > sum / 20) dprintf(2, " %s %.1f", part[i].name, part[i].now / 1e6);
      dprintf(2, "\n");
    }
    ran_at = at(CLOCK_THREAD_CPUTIME_ID);
  }
  for (int i = 0; i < n; i++) part[i].ns = 0;
  cpu0 = at(CLOCK_THREAD_CPUTIME_ID); queue0 = queued(); begun = last = at(CLOCK_MONOTONIC);
  FILE *f = stall ? fopen(stall, "r") : NULL; int secs = 0;
  if (f) { if (fscanf(f, "%d", &secs) != 1) secs = 0; fclose(f); }
  if (secs > 0) { unlink(stall); struct timespec t = {secs, 0}; while (nanosleep(&t, &t)) {} hs_lap((const uint8_t *)"held up", 7); }
}
static int by_size(const void *a, const void *b) { return *(const int32_t *)a - *(const int32_t *)b; }
// Says how it went in all.
void hs_sum(const uint8_t *s, size_t sn) {
  if (piece && wholes) {
    qsort(whole, wholes, sizeof *whole, by_size);
    dprintf(2, "computed in %d turns: p50 %.2f, p95 %.2f, p99 %.2f, worst %.2f ms\n", wholes, whole[wholes / 2] / 1e3, whole[wholes * 95ll / 100] / 1e3, whole[wholes * 99ll / 100] / 1e3, whole[wholes - 1] / 1e3);
    for (int i = 0; i < n; i++) if (part[i].top > piece / 4) dprintf(2, "  %-18s mean %6.3f  worst %6.2f  over the mark %lld times\n", part[i].name, part[i].sum / 1e6 / wholes, part[i].top / 1e6, (long long)part[i].over);
  }
  if (on > 0 && most < INT64_MAX) dprintf(2, "%.*s: %lld turns, %lld slow, the longest %lld ms at %s\n", (int)sn, (const char *)s, (long long)turns, (long long)slow, (long long)worst / 1000000, worst_at);
}
// The longest a player heard nothing at all, and nothing new, and how often they had to get back in.
void hs_silence(float any, float news, int32_t back) { if (on > 0 && most < INT64_MAX) dprintf(2, "line: the longest silence %.2f s, the longest without news %.2f s, came back %d times\n", any, news, back); }
// How long this thread has worked, in nanoseconds.
int64_t hs_worked(void) { return at(CLOCK_THREAD_CPUTIME_ID); }
