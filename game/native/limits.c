// What a plugin's build may take, so that a bad one costs the build and not the server.
// Windows has its own way, in plug_win.h.
#ifndef _WIN32
#define _GNU_SOURCE
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

static uint32_t most_mb, most_secs;
static struct { pid_t pid; int64_t due; char log[4096]; } jobs[64];
static int64_t clock_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec; }

void hp_limits(uint32_t mb, uint32_t secs) { most_mb = mb; most_secs = secs; }
// In the child: a group of its own so all of it can be stopped, its share of memory, and first in line
// when the machine runs out.
void limit_child(void) {
  setpgid(0, 0); if (!most_mb) return;
  struct rlimit m = {(rlim_t)most_mb << 20, (rlim_t)most_mb << 20}, c = {0, 0}; setrlimit(RLIMIT_DATA, &m); setrlimit(RLIMIT_CORE, &c);
  int f = open("/proc/self/oom_score_adj", O_WRONLY); if (f >= 0) { (void)!write(f, "900", 3); close(f); }
}
void watch_child(pid_t p, const char *log) {
  if (p <= 0) return; setpgid(p, p); if (!most_secs) return;
  for (int i = 0; i < 64; i++) if (!jobs[i].pid) { jobs[i].pid = p; jobs[i].due = clock_s() + most_secs; snprintf(jobs[i].log, sizeof jobs[i].log, "%s", log); return; }
}
static void note(int i, const char *s) { int f = open(jobs[i].log, O_WRONLY | O_APPEND); if (f >= 0) { (void)!write(f, s, strlen(s)); close(f); } }
// Stops a build that has had its time.
void check_child(pid_t p) {
  for (int i = 0; i < 64; i++) if (jobs[i].pid == p && jobs[i].due && clock_s() >= jobs[i].due) {
    char b[160]; snprintf(b, sizeof b, "\nerror: this build took longer than %u seconds, so it was stopped\n", most_secs); note(i, b); jobs[i].due = 0; kill(-p, SIGKILL);
  }
}
void forget_child(pid_t p, int killed) {
  for (int i = 0; i < 64; i++) if (jobs[i].pid == p) { if (killed && jobs[i].due) note(i, "\nerror: the compiler was stopped by the system, most likely for want of memory\n"); jobs[i].pid = 0; }
}
void hp_kill(int32_t p) { if (p > 0) kill(p, SIGKILL); }
#else
typedef int limits_are_elsewhere;
#endif
