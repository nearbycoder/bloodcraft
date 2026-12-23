// Starts and stops agent programs, follows their output, and says whether an address is a private one.
#ifdef _WIN32
#include "run_win.h"
#else
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#include "../../game/native/port.h"
extern char **environ;

typedef const uint8_t *B;
static int text(char *to, size_t room, B s, size_t n) { if (n >= room || memchr(s, 0, n)) { *to = 0; return -1; } memcpy(to, s, n); to[n] = 0; return 0; }

// Where a program is: as given if it has a slash, or else the first of that name in `path`.
static void find(char *to, size_t room, const char *name, const char *path) {
  snprintf(to, room, "%s", name); if (strchr(name, '/') || !path) return;
  while (*path) { size_t k = strcspn(path, ":"); if (k && k + strlen(name) + 2 < room) { snprintf(to, room, "%.*s/%s", (int)k, path, name); struct stat s; if (!stat(to, &s) && S_ISREG(s.st_mode) && !access(to, X_OK)) return; } path += k; if (*path) path++; }
  *to = 0;
}

// `args` and `env` are separated by byte 1. An `env` entry without `=` takes that variable away. The
// program gets no other open file of ours, and is told to stop if we die first. With `group` it leads
// a group of its own, so everything it starts can be stopped with it.
int32_t ha_start(B dir, size_t dn, B args, size_t an, B env, size_t en, B log, size_t ln, B in, size_t in_n, uint32_t group) {
  char d[4096], l[4096], i[4096]; if (text(d, sizeof d, dir, dn) || text(l, sizeof l, log, ln) || text(i, sizeof i, in, in_n) || memchr(args, 0, an) || memchr(env, 0, en)) return -1;
  char *v[128], *e[64], *a = malloc(an + 1), *q = malloc(en + 1); int n = 0, m = 0; if (!a || !q) { free(a); free(q); return -1; }
  memcpy(a, args, an); a[an] = 0; memcpy(q, env, en); q[en] = 0;
  for (char *p = a; p && n < 127;) { v[n++] = p; p = strchr(p, 1); if (p) *p++ = 0; } v[n] = NULL;
  for (char *p = q; p && m < 64;) { e[m++] = p; p = strchr(p, 1); if (p) *p++ = 0; }
  // The log is new before anything is started: nobody reads the last run's words as this one's, and
  // a last run that is still going down writes to its own.
  unlink(l); int out = open(l, O_CREAT | O_EXCL | O_WRONLY | O_APPEND | O_CLOEXEC | O_NOFOLLOW, 0600); if (out < 0) { free(a); free(q); return -1; }
  // The game has many threads and a graphics driver, and a plain fork() of that can hang on either side: in handlers
  // the driver hangs on it, or on a lock another thread held. So everything is made ready first, and the child
  // borrows our memory and does nothing but system calls until it is somebody else.
  size_t have = 0; while (environ[have]) have++;
  char **with = malloc((have + (size_t)m + 1) * sizeof *with), found[8300]; size_t w = 0; const char *path = getenv("PATH");
  int from = open(i[0] ? i : "/dev/null", O_RDONLY | O_CLOEXEC); if (!with || from < 0) { free(with); if (from >= 0) close(from); close(out); free(a); free(q); return -1; }
  for (size_t k = 0; k < have; k++) { int ours = 0; for (int o = 0; o < m; o++) { size_t z = strcspn(e[o], "="); if (z && !strncmp(e[o], environ[k], z) && environ[k][z] == '=') ours = 1; } if (!ours) with[w++] = environ[k]; }
  for (int o = 0; o < m; o++) if (strchr(e[o], '=') && e[o][0] != '=') { with[w++] = e[o]; if (!strncmp(e[o], "PATH=", 5)) path = e[o] + 5; } with[w] = NULL;
  find(found, sizeof found, n ? v[0] : "", path);
  sigset_t all, old, none; sigfillset(&all); sigemptyset(&none); pthread_sigmask(SIG_SETMASK, &all, &old);    // no handler of ours may run in the child
  pid_t me = getpid();
#ifdef __APPLE__
  pid_t p = fork(); // what ends it with us there needs memory of its own
#else
  pid_t p = vfork();
#endif
  if (p == 0) {
    if (group) setpgid(0, 0);
#ifdef __APPLE__
    port_tie(me);
#else
    prctl(PR_SET_PDEATHSIG, SIGTERM); if (getppid() != me) _exit(125);
#endif
    struct sigaction plain; memset(&plain, 0, sizeof plain); plain.sa_handler = SIG_DFL; for (int k = 1; k < NSIG; k++) if (k != SIGKILL && k != SIGSTOP) sigaction(k, &plain, NULL);
    sigprocmask(SIG_SETMASK, &none, NULL);
    dup2(from, 0); dup2(out, 1); dup2(out, 2); port_close_from(3);
    if (chdir(d)) _exit(126); execve(found, v, with); _exit(127);
  }
  pthread_sigmask(SIG_SETMASK, &old, NULL); close(from); close(out); free(with); free(a); free(q); return p;
}
// -1 while it runs, otherwise how it ended: its code, 254 if a signal ended it, 255 if it is not ours.
int32_t ha_done(int32_t pid) { int s; pid_t r = waitpid(pid, &s, WNOHANG); if (r == 0) return -1; return r < 0 ? 255 : WIFEXITED(s) ? WEXITSTATUS(s) : 254; }
void ha_stop(int32_t pid, uint32_t group, uint32_t hard) { if (pid > 1) kill(group ? -pid : pid, hard ? SIGKILL : SIGTERM); }
// Bytes of a file from `at` on: how many, or 0 for none yet.
int32_t ha_tail(B path, size_t pn, uint64_t at, uint8_t *b, size_t n) {
  char f[4096]; if (text(f, sizeof f, path, pn)) return 0; int h = open(f, O_RDONLY | O_CLOEXEC); if (h < 0) return 0;
  ssize_t r = pread(h, b, n > 0x7fffffff ? 0x7fffffff : n, (off_t)at); close(h); return r < 0 ? 0 : (int32_t)r;
}
// Writes a file only its owner may read, all or nothing.
int32_t ha_secret(B path, size_t pn, B data, size_t n) {
  char f[4096], t[4104]; if (text(f, sizeof f, path, pn)) return 0; snprintf(t, sizeof t, "%s.new", f); unlink(t);
  int h = open(t, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC | O_NOFOLLOW, 0600); if (h < 0) return 0;
  while (n) { ssize_t r = write(h, data, n); if (r <= 0) { close(h); unlink(t); return 0; } data += r; n -= r; }
  return close(h) == 0 && rename(t, f) == 0;
}
int32_t ha_folder(B path, size_t pn) { char f[4096]; if (text(f, sizeof f, path, pn)) return 0; if (mkdir(f, 0700) && errno != EEXIST) return 0; struct stat s; return !lstat(f, &s) && S_ISDIR(s.st_mode) && !chmod(f, 0700); }
// Whether a file could be read by anybody but its owner.
int32_t ha_open_to_others(B path, size_t pn) { char f[4096]; struct stat s; if (text(f, sizeof f, path, pn) || stat(f, &s)) return 0; return (s.st_mode & 077) != 0 || s.st_uid != getuid(); }
// Whether a program can be found and run.
int32_t ha_have(B name, size_t nn) {
  char f[4096], t[8300]; if (text(f, sizeof f, name, nn) || !f[0]) return 0; if (strchr(f, '/')) return access(f, X_OK) == 0;
  const char *p = getenv("PATH"); if (!p) return 0;
  while (*p) { size_t k = strcspn(p, ":"); if (k && k < 4096) { snprintf(t, sizeof t, "%.*s/%s", (int)k, p, f); struct stat s; if (!stat(t, &s) && S_ISREG(s.st_mode) && !access(t, X_OK)) return 1; } p += k; if (*p) p++; }
  return 0;
}
int32_t ha_alone(void) { return getppid() == 1; }
static void sockets(void) {}
#endif

static int private4(uint32_t a) { return a >> 24 == 127 || a >> 24 == 10 || a >> 20 == 0xAC1 || a >> 16 == 0xC0A8 || a >> 16 == 0xA9FE || (a >> 22) == (0x64400000u >> 22); }
static int private6(const uint8_t *b) {
  static const uint8_t mapped[12] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff}, one[16] = {[15] = 1};
  if (!memcmp(b, mapped, 12)) return private4((uint32_t)b[12] << 24 | b[13] << 16 | b[14] << 8 | b[15]);
  return !memcmp(b, one, 16) || (b[0] & 0xfe) == 0xfc || (b[0] == 0xfe && (b[1] & 0xc0) == 0x80);
}
// Looks a host up. 0 it is unknown, 1 every address is on this machine or a private network, 2 it is
// not. The address goes into `to`, so the connection can be made to exactly what was checked.
int32_t ha_where(B host, size_t hn, uint8_t *to, size_t room) {
  char h[256], t[INET6_ADDRSTRLEN] = ""; if (text(h, sizeof h, host, hn)) return 0;
  struct addrinfo q = {.ai_socktype = SOCK_STREAM}, *r, *i; sockets(); if (getaddrinfo(h, NULL, &q, &r)) return 0; int all = 1, any = 0;
  for (i = r; i; i = i->ai_next) {
    int ok = 0; const void *a = NULL;
    if (i->ai_family == AF_INET) { a = &((struct sockaddr_in *)i->ai_addr)->sin_addr; ok = private4(ntohl(((struct sockaddr_in *)i->ai_addr)->sin_addr.s_addr)); }
    else if (i->ai_family == AF_INET6) { a = &((struct sockaddr_in6 *)i->ai_addr)->sin6_addr; ok = private6(((struct sockaddr_in6 *)i->ai_addr)->sin6_addr.s6_addr); }
    else continue;
    if (!any || (i->ai_family == AF_INET && strchr(t, ':'))) inet_ntop(i->ai_family, a, t, sizeof t);
    any = 1; if (!ok) all = 0;
  }
  freeaddrinfo(r); if (!any) return 0; size_t k = strlen(t); if (k + 1 > room) return 0; memcpy(to, t, k + 1); return all ? 1 : 2;
}
