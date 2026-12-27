// Runs the tunnel helper beside the game: finds it, starts it with nothing it doesn't need, reads what
// it prints through a pipe (never a file: the invite code is in there), and makes sure it dies with us.
// What to run and what the lines mean is all in tunnel.blood.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "port.h"
#ifdef _WIN32
#include "tunnel_win.h"
#else
#include <dirent.h>
#include <sys/resource.h>
#include <sys/wait.h>

typedef const uint8_t *B;
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }
static int32_t give(const char *t, uint8_t *b, size_t n) { size_t k = strlen(t); if (k > n) return 0; memcpy(b, t, k); return (int32_t)k; }
static uint64_t ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000; }

static int runs(const char *p) { struct stat s; return !stat(p, &s) && S_ISREG(s.st_mode) && !access(p, X_OK); }
// The helper beside the game, or on PATH. BLOODCRAFT_TAILCAT names another, or "none" to do without.
int32_t hs_tube_find(uint8_t *b, size_t n) {
  char p[4400], me[4096]; const char *o = getenv("BLOODCRAFT_TAILCAT"); if (o && *o) return runs(o) ? give(o, b, n) : 0;
  ssize_t k = port_self(me, sizeof me - 1);
  if (k > 0) { me[k] = 0; char *s = strrchr(me, '/'); if (s) { *s = 0; snprintf(p, sizeof p, "%s/tailcat", me); if (runs(p)) return give(p, b, n); } }
  for (const char *s = getenv("PATH"); s && *s;) {
    const char *e = strchrnul(s, ':'); int l = (int)(e - s);
    if (l > 0 && l < 4096 && *s == '/') { snprintf(p, sizeof p, "%.*s/tailcat", l, s); if (runs(p)) return give(p, b, n); }
    s = *e ? e + 1 : e;
  }
  return 0;
}

// The script that fetches it, beside the game's own files.
// Not on a Mac: there is nothing to download, and a file added to a sealed app would break the seal. Nor where the game lies
// in a place that can't be written to, such as an AppImage.
int32_t hs_tube_fetcher(uint8_t *b, size_t n) {
#ifdef __APPLE__
  (void)b; (void)n; return 0;
#else
  char p[4400], me[4096]; ssize_t k = port_self(me, sizeof me - 1); if (k <= 0) return 0; me[k] = 0; char *s = strrchr(me, '/'); if (!s) return 0; *s = 0;
  snprintf(p, sizeof p, "%s/../tools/fetch-tailcat", me); return !access(me, W_OK) && runs(p) ? give(p, b, n) : 0;
#endif
}
// What sort of copy this is, for telling the player how to get the helper: 1 on a Mac, 2 on Windows, else 0, and 4 more when
// it was built here from its source.
int32_t hs_tube_copy(void) {
  char p[4400], me[4096]; ssize_t k = port_self(me, sizeof me - 1); int source = 0;
  if (k > 0) { me[k] = 0; char *s = strrchr(me, '/'); if (s) { *s = 0; snprintf(p, sizeof p, "%s/../workspace.blood", me); source = access(p, R_OK) ? 0 : 4; } }
#ifdef __APPLE__
  source |= 1;
#endif
  return source;
}

// ---- a folder only this user can open, for the socket and a key while it is needed ----
// Empties one, with what the helper keeps there for itself: a list of relays, and nothing else so far. Never follows a link.
static void empty(int f, int deep) {
  DIR *d = fdopendir(f); struct dirent *e; if (!d) { close(f); return; }
  while ((e = readdir(d))) {
    if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..") || !unlinkat(dirfd(d), e->d_name, 0)) continue;
    int in = deep ? openat(dirfd(d), e->d_name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC) : -1; if (in >= 0) empty(in, deep - 1);
    unlinkat(dirfd(d), e->d_name, AT_REMOVEDIR);
  }
  closedir(d);
}
static void sweep(const char *top) {
  // Folders left by games that crashed. Each is named after the process that made it.
  DIR *d = opendir(top); struct dirent *e; if (!d) return;
  while ((e = readdir(d))) {
    int pid; if (sscanf(e->d_name, "bloodcraft-far-%d-", &pid) != 1 || pid <= 0 || !kill(pid, 0) || errno != ESRCH) continue;
    char p[4400]; struct stat s; snprintf(p, sizeof p, "%s/%s", top, e->d_name); if (lstat(p, &s) || !S_ISDIR(s.st_mode) || s.st_uid != getuid()) continue;
    int f = open(p, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC); if (f < 0) continue;
    empty(f, 6); rmdir(p);
  }
  closedir(d);
}
int32_t hs_tube_room(uint8_t *b, size_t n) {
  const char *top = getenv("XDG_RUNTIME_DIR"); if (!top || *top != '/' || strlen(top) > 60) top = "/tmp";
  sweep(top); char p[128]; snprintf(p, sizeof p, "%s/bloodcraft-far-%d-XXXXXX", top, (int)getpid());
  return mkdtemp(p) ? give(p, b, n) : 0;
}
void hs_tube_unroom(B d, size_t dn) {
  char p[128]; cstr(p, sizeof p, d, dn); if (!strstr(p, "/bloodcraft-far-")) return;
  int f = open(p, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC); if (f >= 0) empty(f, 6);
  rmdir(p);
}
// Writes a secret where only this user can read it, all at once or not at all.
int32_t hs_tube_hide(B at, size_t an, B b, size_t n) {
  char p[4096], q[4110]; cstr(p, sizeof p, at, an); snprintf(q, sizeof q, "%s.new", p); unlink(q);
  int f = open(q, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600); if (f < 0) return 0;
  int ok = write(f, b, n) == (ssize_t)n && !fsync(f); close(f); if (!ok || rename(q, p)) { unlink(q); return 0; } return 1;
}
// Makes a folder nobody else can look into, or tightens one that is there.
int32_t hs_tube_vault(B at, size_t an) { char p[4096]; struct stat s; cstr(p, sizeof p, at, an); if (mkdir(p, 0700) && errno != EEXIST) return 0; return !lstat(p, &s) && S_ISDIR(s.st_mode) && s.st_uid == getuid() && !chmod(p, 0700); }
// Whether nobody but this user can read a file.
int32_t hs_tube_hidden(B at, size_t an) { char p[4096]; struct stat s; cstr(p, sizeof p, at, an); return !lstat(p, &s) && S_ISREG(s.st_mode) && s.st_uid == getuid() && !(s.st_mode & 077); }

// ---- the helper ----
static struct tube { pid_t pid; int out; int code; uint64_t kill_at, hard_at; } tube[16];
static void tend(void) {
  uint64_t t = ms(); char bin[4096];
  for (int i = 0; i < 16; i++) if (tube[i].pid > 0) {
    // One that is leaving still talks. Nobody listening would end it before its last words got through.
    if (tube[i].kill_at) while (read(tube[i].out, bin, sizeof bin) > 0) {}
    int s; pid_t r = waitpid(tube[i].pid, &s, WNOHANG);
    if (r == tube[i].pid || (r < 0 && errno == ECHILD)) { tube[i].code = r > 0 && WIFEXITED(s) ? WEXITSTATUS(s) : 254; tube[i].pid = -1; if (tube[i].kill_at) { close(tube[i].out); tube[i] = (struct tube){0}; } continue; }
    if (tube[i].hard_at && t >= tube[i].hard_at) kill(tube[i].pid, SIGKILL); else if (tube[i].kill_at && t >= tube[i].kill_at && !tube[i].hard_at) { kill(tube[i].pid, SIGTERM); tube[i].hard_at = t + 1500; }
  }
}
// What it may know of our environment: how to reach the internet, and nothing about who is playing.
static const char *const lets[] = {"HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "ALL_PROXY", "https_proxy", "http_proxy", "no_proxy", "all_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR"};
static const char *const trial[] = {"TS_DEBUG_TAILCAT_LOCAL_DERP", "TS_DEBUG_ALWAYS_USE_DERP"};
// Starts `prog` in `room`, its arguments separated by byte 1. Returns its number, or 0.
int32_t hs_tube_start(B prog, size_t pn, B room, size_t rn, B args, size_t an) {
  tend(); int k = 0; while (k < 16 && tube[k].pid) k++; if (k == 16) return 0;
  char p[4096], d[4096], *v[24], *e[20], a[4096]; int n = 0, m = 0, io[2]; if (an >= sizeof a) return 0; cstr(p, sizeof p, prog, pn); cstr(d, sizeof d, room, rn); cstr(a, sizeof a, args, an);
  v[n++] = "tailcat"; for (char *s = a; s && n < 23;) { v[n++] = s; s = strchr(s, 1); if (s) *s++ = 0; } v[n] = NULL;
  for (size_t i = 0; i < sizeof lets / sizeof *lets; i++) { const char *g = getenv(lets[i]); if (g && asprintf(&e[m], "%s=%s", lets[i], g) >= 0) m++; }
  if (getenv("BLOODCRAFT_FAR_TRIAL")) for (int i = 0; i < 2; i++) { const char *g = getenv(trial[i]); if (g && asprintf(&e[m], "%s=%s", trial[i], g) >= 0) m++; }
  // PATH is a plain one, since the player's own often has their name in it.
  if (asprintf(&e[m], "HOME=%s", d) >= 0) m++; e[m++] = strdup("PATH=/usr/local/bin:/usr/bin:/bin:/run/current-system/sw/bin"); e[m] = NULL;
  if (pipe2(io, O_CLOEXEC)) { for (int i = 0; i < m; i++) free(e[i]); return 0; }
  int null = open("/dev/null", O_RDWR | O_CLOEXEC); pid_t us = getpid(), c = fork();
  if (!c) {
    // A game that crashes can't tidy up, so the kernel is asked to.
    port_tie(us); struct rlimit none = {0, 0}; setrlimit(RLIMIT_CORE, &none);
    sigset_t z; sigemptyset(&z); sigprocmask(SIG_SETMASK, &z, NULL); setpgid(0, 0); signal(SIGPIPE, SIG_DFL);
    dup2(null, 0); dup2(io[1], 1); dup2(io[1], 2); port_close_from(3);
    if (chdir(d)) _exit(126); execve(p, v, e); _exit(127);
  }
  for (int i = 0; i < m; i++) free(e[i]); close(io[1]); if (null >= 0) close(null); if (c < 0) { close(io[0]); return 0; }
  fcntl(io[0], F_SETFL, O_NONBLOCK); fcntl(io[0], F_SETPIPE_SZ, 1 << 20); tube[k] = (struct tube){.pid = c, .out = io[0]}; return k + 1;
}
static struct tube *of(int32_t h) { return h > 0 && h <= 16 && tube[h - 1].pid ? tube + h - 1 : NULL; }
// Bytes printed since last time, 0 for none, -1 once it has said its last.
int32_t hs_tube_read(int32_t h, uint8_t *b, size_t n) { struct tube *t = of(h); if (!t) return -1; ssize_t r = read(t->out, b, n); if (r > 0) return (int32_t)r; return r < 0 && (errno == EAGAIN || errno == EINTR) ? 0 : -1; }
// -1 while it runs, then its exit code. 127: it could not be run at all.
int32_t hs_tube_over(int32_t h) { tend(); struct tube *t = of(h); return !t ? 254 : t->pid > 0 ? -1 : t->code; }
int32_t hs_tube_pid(int32_t h) { struct tube *t = of(h); return t && t->pid > 0 ? (int32_t)t->pid : 0; }
// Stops it after `wait` ms, long enough for last words to get through. The number is spent.
void hs_tube_stop(int32_t h, uint32_t wait) {
  struct tube *t = of(h); if (!t) return;
  if (t->pid < 0) { close(t->out); *t = (struct tube){0}; return; }
  t->kill_at = ms() + wait; tend();
}
void hs_tube_tend(void) { tend(); }
// Waits for those already told to stop, then makes the rest. For the end of the game.
void hs_tube_end(void) {
  for (uint64_t t0 = ms(); ms() - t0 < 900;) { tend(); int left = 0; for (int i = 0; i < 16; i++) left += tube[i].pid > 0 && tube[i].kill_at; if (!left) break; usleep(10000); }
  for (int i = 0; i < 16; i++) if (tube[i].pid > 0) { kill(tube[i].pid, SIGKILL); waitpid(tube[i].pid, NULL, 0); tube[i].pid = 0; }
}

// ---- the door its visitors come through ----
int32_t hs_tube_door(B room, size_t n) {
  struct sockaddr_un a = {.sun_family = AF_UNIX}; char d[128]; cstr(d, sizeof d, room, n); if (snprintf(a.sun_path, sizeof a.sun_path, "%s/door", d) >= (int)sizeof a.sun_path) return -1;
  int f = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0); mode_t m = umask(0177); int r = bind(f, (void *)&a, sizeof a); umask(m);
  if (r || listen(f, 16)) { close(f); return -1; } return f;
}
// The next visitor, but only one the helper itself brought. -1 for none.
int32_t hs_tube_visitor(int32_t door, int32_t h) {
  struct tube *t = of(h);
  for (int i = 0; i < 8; i++) {
    int f = door < 0 ? -1 : accept4(door, NULL, NULL, SOCK_NONBLOCK | SOCK_CLOEXEC); if (f < 0) return -1;
    pid_t pid; uid_t uid; if (t && t->pid > 0 && !port_peer(f, &pid, &uid) && pid == t->pid) return f;
    close(f);
  }
  return -1;
}
int32_t hs_tube_trial(void) { return getenv("BLOODCRAFT_FAR_TRIAL") != NULL; }
int32_t hs_tube_tty(void) { return isatty(2); }
#endif
