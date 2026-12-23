// The control socket that `bcraft` and other local tools talk to.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifndef _WIN32
#include <poll.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/un.h>
#include <unistd.h>
#endif
#include "port.h"

typedef const uint8_t *B;
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }

// ---- control socket: one request per connection, this user only ----
static int lfd = -1, cfd = -1; static char spath[108];
int32_t hc_listen(B p, size_t n) {
  struct sockaddr_un a = {.sun_family = AF_UNIX}; if (n >= sizeof a.sun_path) return 0; cstr(a.sun_path, sizeof a.sun_path, p, n);
  // Only ever replace a socket of our own. The path may name a file someone cares about, or another user's trap.
  struct stat st; if (!lstat(a.sun_path, &st) && (!S_ISSOCK(st.st_mode) || st.st_uid != getuid())) return 0;
  int t = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
  if (!connect(t, (void *)&a, sizeof a)) { close(t); return 0; }
  close(t); unlink(a.sun_path); lfd = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
  mode_t m = umask(0177); int r = bind(lfd, (void *)&a, sizeof a); umask(m);
  if (r || listen(lfd, 16)) { close(lfd); lfd = -1; return 0; }
  strcpy(spath, a.sun_path); return 1;
}
// Requests on their way in and answers on their way out. A tool that is slow to write or to read, or that gets no core on
// a busy machine, waits here and not in the game.
static struct { int fd; uint8_t *b; size_t n, cap; int64_t at; } ask[16]; static struct { int fd; uint8_t *b; size_t n, off; int64_t at; } ans[32]; static int asks, anss;
static int64_t ms_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000ll + t.tv_nsec / 1000000; }
void hc_push(void) {
  for (int i = 0; i < anss; i++) {
    ssize_t r = send(ans[i].fd, ans[i].b + ans[i].off, ans[i].n - ans[i].off, MSG_NOSIGNAL | MSG_DONTWAIT); if (r > 0) { ans[i].off += r; ans[i].at = ms_now(); }
    int over = ans[i].off == ans[i].n || (r < 0 && errno != EAGAIN && errno != EINTR) || ms_now() - ans[i].at > 10000;
    if (over) { close(ans[i].fd); free(ans[i].b); ans[i--] = ans[--anss]; }
  }
}
static void say(int f, B p, size_t n) {
  if (f < 0) return;
  ssize_t r = send(f, p, n, MSG_NOSIGNAL | MSG_DONTWAIT); size_t g = r > 0 ? (size_t)r : 0; if (g == n || (r < 0 && errno != EAGAIN && errno != EINTR) || anss == 32) { close(f); return; }
  ans[anss].b = malloc(n - g); memcpy(ans[anss].b, p + g, n - g); ans[anss].n = n - g; ans[anss].off = 0; ans[anss].fd = f; ans[anss++].at = ms_now();
}
// Bytes of the next request, or 0. The connection waits for hc_reply. Never waits.
int32_t hc_poll(uint8_t *b, size_t n) {
  hc_push(); if (lfd < 0) return 0;
  while (asks < 16) {
    int f = accept4(lfd, NULL, NULL, SOCK_CLOEXEC | SOCK_NONBLOCK); if (f < 0) break;
    pid_t pid; uid_t uid; if (port_peer(f, &pid, &uid) || uid != getuid()) { close(f); continue; }
    ask[asks].fd = f; ask[asks].b = NULL; ask[asks].n = ask[asks].cap = 0; ask[asks++].at = ms_now();
  }
  for (int i = 0; i < asks; i++) {
    int whole = 0, bad = 0;
    for (;;) {
      if (ask[i].n == ask[i].cap) { if (ask[i].cap >= n) { bad = 1; break; } ask[i].cap = ask[i].cap ? ask[i].cap * 4 : 4096; if (ask[i].cap > n) ask[i].cap = n; ask[i].b = realloc(ask[i].b, ask[i].cap); }
      ssize_t r = read(ask[i].fd, ask[i].b + ask[i].n, ask[i].cap - ask[i].n);
      if (r > 0) { ask[i].n += r; ask[i].at = ms_now(); continue; }
      if (r == 0 || (errno != EAGAIN && errno != EINTR)) whole = 1;
      break;
    }
    // Some never say that they are done.
    int64_t idle = ms_now() - ask[i].at; if (ask[i].n && idle > 200) whole = 1; if (!whole && !bad && idle < 5000) continue;
    int f = ask[i].fd; size_t g = bad ? 0 : ask[i].n; if (g) memcpy(b, ask[i].b, g); free(ask[i].b);
    for (int k = i + 1; k < asks; k++) ask[k - 1] = ask[k];
    asks--; i--;
    if (bad) { static const char m[] = "error: that is too much at once\n"; say(f, (B)m, sizeof m - 1); continue; }
    if (!g) { close(f); continue; }
    cfd = f; return (int32_t)g;
  }
  return 0;
}
// Watchers: connections kept open and told what happens. One that can't keep up is dropped, so it never slows the game.
static int wfd[16], wn = 0;
int32_t hc_tell(B p, size_t n) {
  for (int i = 0; i < wn; i++) { struct pollfd q = {wfd[i], 0, 0}; if ((poll(&q, 1, 0) > 0 && q.revents & (POLLHUP | POLLERR)) || (n && send(wfd[i], p, n, MSG_NOSIGNAL | MSG_DONTWAIT) != (ssize_t)n)) { close(wfd[i]); wfd[i--] = wfd[--wn]; } }
  return wn;
}
int32_t hc_keep(void) { hc_tell(NULL, 0); if (cfd < 0 || wn == 16) return 0; wfd[wn++] = cfd; cfd = -1; return 1; }
void hc_reply(B p, size_t n) { say(cfd, p, n); cfd = -1; }
// Sets the request being answered aside, to be answered later by the number this gives.
int32_t hc_hold(void) { int f = cfd; cfd = -1; return f; }
void hc_answer(int32_t f, B p, size_t n) { say(f, p, n); }
void hc_close(void) { if (lfd >= 0) { close(lfd); unlink(spath); } lfd = -1; }
// For waiting on all of it beside other things. At most 49.
int hc_doors(struct pollfd *p) {
  int n = 0; if (lfd >= 0 && asks < 16) p[n++] = (struct pollfd){lfd, POLLIN, 0};
  for (int i = 0; i < asks; i++) p[n++] = (struct pollfd){ask[i].fd, POLLIN, 0};
  for (int i = 0; i < anss; i++) p[n++] = (struct pollfd){ans[i].fd, POLLOUT, 0};
  return n;
}
int hc_busy(void) { return asks + anss; }
// Sends a line to another server's control socket. Returns the bytes of its answer, or -1.
int32_t hc_ask(B p, size_t n, B q, size_t qn, uint8_t *b, size_t bn) {
  struct sockaddr_un a = {.sun_family = AF_UNIX}; if (n >= sizeof a.sun_path) return -1; cstr(a.sun_path, sizeof a.sun_path, p, n);
  int f = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0); struct timeval tv = {5, 0}; size_t g = 0; if (f < 0) return -1;
  setsockopt(f, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv); setsockopt(f, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
  if (connect(f, (void *)&a, sizeof a) || send(f, q, qn, MSG_NOSIGNAL) != (ssize_t)qn) { close(f); return -1; }
  shutdown(f, SHUT_WR); while (g < bn) { ssize_t r = read(f, b + g, bn - g); if (r <= 0) break; g += r; } close(f); return (int32_t)g;
}
