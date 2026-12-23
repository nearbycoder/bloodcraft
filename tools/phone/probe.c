// Runs the tests that core_tests.py collected. probe: how many. probe N: runs one, and says its name and how long it took.
// probe A B: runs those from A up to B, each in a process of its own, and ends with how many failed.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
uint32_t probe_count(void); uint32_t probe_name(uint32_t i, uint8_t *o, size_t n); void probe_run(uint32_t i);
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec / 1e9; }
static void one(uint32_t i) {
  uint8_t b[400]; uint32_t n = probe_name(i, b, sizeof b); double t = now(); probe_run(i);
  printf("ok   %u %.2fs %.*s\n", i, now() - t, (int)n, b); fflush(stdout);
}
int main(int c, char **v) {
  uint32_t all = probe_count(); if (c < 2) { printf("%u\n", all); return 0; }
  uint32_t a = (uint32_t)atoi(v[1]); if (c < 3) { one(a); return 0; }
  uint32_t b = (uint32_t)atoi(v[2]), bad = 0; if (b > all) b = all;
  for (uint32_t i = a; i < b; i++) {
    pid_t p = fork(); if (!p) { alarm(300); one(i); _exit(0); }
    int s = 1; waitpid(p, &s, 0);
    if (s) { uint8_t t[400]; uint32_t n = probe_name(i, t, sizeof t); printf("FAIL %u status %d %.*s\n", i, s, (int)n, t); fflush(stdout); bad++; }
  }
  printf("%u to %u: %u failed\n", a, b, bad); return bad != 0;
}
