// What a server with no window needs from the system: one at a time per folder, waiting without
// spinning, saves that survive a power cut, and a log.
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
#define strdup _strdup
#define unsetenv(k) _putenv_s(k, "")
#define setenv(k, v, over) _putenv_s(k, v)
#define PATHS ";"
#define USUAL ""
#else
#include <poll.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#define PATHS ":"
#define USUAL "/usr/bin:/bin"
#endif

typedef const uint8_t *B;
int hc_doors(struct pollfd *p); int hc_busy(void);
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }

// 1 when this process now holds `path`; the lock goes when the process does, however it ends.
int32_t hv_lock(B p, size_t n) {
#ifdef _WIN32
  // Opened for nobody else, and never closed.
  char b[4096]; wchar_t w[4200]; if (!port_wide(cstr(b, sizeof b, p, n), w, 4200)) return 0;
  return CreateFileW(w, GENERIC_READ | GENERIC_WRITE, 0, NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL) != INVALID_HANDLE_VALUE;
#else
  char b[4096]; int f = open(cstr(b, sizeof b, p, n), O_RDWR | O_CREAT | O_CLOEXEC, 0600); if (f < 0) return 0;
  if (flock(f, LOCK_EX | LOCK_NB)) { close(f); return 0; } return 1;
#endif
}
// Sleeps until somebody knocks, types or calls a tool, or `ms` pass.
void hv_wait(int32_t door, int32_t typing, int32_t ms) {
  struct pollfd p[64] = {{door, POLLIN, 0}, {typing ? 0 : -1, POLLIN, 0}}; int n = 2 + hc_doors(p + 2);
  // A tool that never says it is done is answered after a moment without a word, so look again soon.
  if (hc_busy() && ms > 50) ms = 50;
#ifdef _WIN32
  // Its poll takes sockets only, 16 of them, and what is typed comes by another way, so this looks up more often.
  struct pollfd q[16]; int k = 0; for (int i = 0; i < n && k < 16; i++) if (i != 1 && p[i].fd >= 0) q[k++] = p[i];
  if (typing && ms > 100) ms = 100;
  if (k) poll(q, k, ms); else usleep(ms * 1000ll);
#else
  poll(p, n, ms);
#endif
}
#ifdef _WIN32 // which has no signals, and whose files are their user's alone when they are made that way
void hv_begin(void) {}
int32_t hv_reload(void) { return 0; }
void hv_private(B p, size_t n) { (void)p; (void)n; }
#else
static volatile sig_atomic_t hup; static void on_hup(int s) { (void)s; hup = 1; }
void hv_begin(void) { struct sigaction a = {0}; a.sa_handler = on_hup; a.sa_flags = SA_RESTART; sigaction(SIGHUP, &a, NULL); signal(SIGPIPE, SIG_IGN); }
int32_t hv_reload(void) { int h = hup; hup = 0; return h; }
void hv_private(B p, size_t n) { char b[4096]; (void)!chmod(cstr(b, sizeof b, p, n), 0600); }
#endif
int32_t hv_root(void) { return geteuid() == 0; }
int32_t hv_others_read(B p, size_t n) { char b[4096]; struct stat s; int f = open(cstr(b, sizeof b, p, n), O_RDONLY | O_CLOEXEC); if (f < 0) return 0; int r = !fstat(f, &s) && s.st_mode & 077; close(f); return r; }
// Programs in this folder are found first by whatever is started from here.
void hv_path(B p, size_t n) { char b[4096], v[8192]; const char *o = getenv("PATH"); snprintf(v, sizeof v, "%s" PATHS "%s", cstr(b, sizeof b, p, n), o ? o : USUAL); setenv("PATH", v, 1); }
// A secret given in the environment. Asking takes it out of there, so nothing started from here inherits it, and keeps it
// for the next time. Its length, or -1 when there is none.
int32_t hv_secret(B p, size_t n, uint8_t *b, size_t cap) {
  static struct { char *name, *value; } kept[8]; char k[256]; cstr(k, sizeof k, p, n); int i = 0;
  while (i < 8 && kept[i].name && strcmp(kept[i].name, k)) i++;
  if (i == 8) return -1;
  char *v = getenv(k);
  if (v && !kept[i].name) { kept[i].name = strdup(k); kept[i].value = strdup(v); }
  if (v) { memset(v, 0, strlen(v)); unsetenv(k); }
  if (!kept[i].name || !kept[i].value) return -1;
  size_t l = strlen(kept[i].value); memcpy(b, kept[i].value, l < cap ? l : cap); return (int32_t)l;
}
int32_t hv_runs(B p, size_t n) { char b[4096]; return !access(cstr(b, sizeof b, p, n), X_OK); }

// ---- saves ----
#ifdef _WIN32 // where a rename waits for the disk
static void sync_dir(const char *path) { (void)path; }
#else
static int sync_dir(const char *path) {
  char d[4096]; snprintf(d, sizeof d, "%s", path); char *q = strrchr(d, '/'); if (q) *q = 0; else strcpy(d, ".");
  int f = open(*d ? d : "/", O_RDONLY | O_DIRECTORY | O_CLOEXEC); if (f < 0) return 0; int r = fsync(f); close(f); return r;
}
#endif
// Writes beside the old file, makes sure it reached the disk, then swaps it in. 0, or the error number.
int32_t hv_store(B p, size_t pn, B d, size_t n) {
  char path[4000], tmp[4096]; cstr(path, sizeof path, p, pn); snprintf(tmp, sizeof tmp, "%s.new", path);
  int f = open(tmp, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600), e = 0; if (f < 0) return errno;
  while (n && !e) { ssize_t r = write(f, d, n); if (r < 0) { if (errno != EINTR) e = errno; } else { d += r; n -= r; } }
  if (!e && fsync(f)) e = errno;
  if (close(f) && !e) e = errno;
  if (!e && rename(tmp, path)) e = errno;
  if (e) unlink(tmp); else sync_dir(path);
  return e ? e : 0;
}
void hv_settle(B p, size_t n) { char b[4096]; int f = open(cstr(b, sizeof b, p, n), O_RDWR | O_CLOEXEC); if (f >= 0) { fsync(f); close(f); } sync_dir(b); }
int32_t hv_error(int32_t e, uint8_t *b, size_t n) { const char *s = strerror(e); size_t k = strlen(s); if (k > n) k = n; memcpy(b, s, k); return (int32_t)k; }
// A copy of this process that holds the world exactly as it is now. It saves while the game goes on. -1 when there can be none.
#ifdef _WIN32
int32_t hv_fork(void) { return -1; }
#else
int32_t hv_fork(void) { fflush(NULL); pid_t me = getpid(), p = fork(); if (p == 0) port_tie(me); return p; }
#endif
void hv_exit(int32_t code) { _exit(code); }
// Keeps the file as it is now under a second name. Saves replace the file, so the second name stays put.
#ifdef _WIN32
int32_t hv_link(B from, size_t fn, B to, size_t tn) { char b[4096]; wchar_t v[4200], w[4200]; return port_wide(cstr(b, sizeof b, from, fn), v, 4200) && port_wide(cstr(b, sizeof b, to, tn), w, 4200) && CreateHardLinkW(w, v, NULL) ? 0 : EIO; }
static int which(B p, size_t n, BY_HANDLE_FILE_INFORMATION *i) {
  char b[4096]; wchar_t w[4200]; if (!port_wide(cstr(b, sizeof b, p, n), w, 4200)) return 0;
  HANDLE h = CreateFileW(w, FILE_READ_ATTRIBUTES, 7, NULL, OPEN_EXISTING, 0, NULL); if (h == INVALID_HANDLE_VALUE) return 0;
  int ok = GetFileInformationByHandle(h, i); CloseHandle(h); return ok;
}
int32_t hv_same(B x, size_t xn, B y, size_t yn) { BY_HANDLE_FILE_INFORMATION a, b; return which(x, xn, &a) && which(y, yn, &b) && a.dwVolumeSerialNumber == b.dwVolumeSerialNumber && a.nFileIndexHigh == b.nFileIndexHigh && a.nFileIndexLow == b.nFileIndexLow; }
#else
int32_t hv_link(B from, size_t fn, B to, size_t tn) { char a[4096], b[4096]; cstr(a, sizeof a, from, fn); cstr(b, sizeof b, to, tn); return link(a, b) ? errno : 0; }
int32_t hv_same(B x, size_t xn, B y, size_t yn) { char a[4096], b[4096]; struct stat s, t; return !stat(cstr(a, sizeof a, x, xn), &s) && !stat(cstr(b, sizeof b, y, yn), &t) && s.st_dev == t.st_dev && s.st_ino == t.st_ino; }
#endif

// ---- log ----
static int lf = -1; static char lpath[4000]; static int64_t lmost, lsize; static int lkeep;
static void log_open(void) { struct stat s; lf = open(lpath, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600); lsize = lf >= 0 && !fstat(lf, &s) ? s.st_size : 0; }
// An empty path stops writing to a file. 1 when it worked.
int32_t hv_log(B p, size_t n, int64_t most, int32_t keep) { if (lf >= 0) close(lf); lf = -1; if (!n) return 1; cstr(lpath, sizeof lpath, p, n); lmost = most; lkeep = keep; log_open(); return lf >= 0; }
int32_t hv_now(uint8_t *b, size_t n) { time_t t = time(NULL); struct tm m; localtime_r(&t, &m); char s[32]; size_t k = strftime(s, sizeof s, "%Y-%m-%d_%H-%M-%S", &m); if (k > n) return 0; memcpy(b, s, k); return (int32_t)k; }
void hv_say(B p, size_t n) {
  static int journal = -1; if (journal < 0) journal = getenv("JOURNAL_STREAM") != NULL;
  char *l = malloc(n + 40); if (!l) return; time_t t = time(NULL); struct tm m; localtime_r(&t, &m); size_t k = strftime(l, 32, "%Y-%m-%d %H:%M:%S  ", &m), at = k;
  // One line per entry, whatever a player typed.
  for (size_t i = 0; i < n; i++) l[at++] = p[i] < 32 || p[i] == 127 ? ' ' : (char)p[i];
  l[at++] = '\n'; size_t skip = journal ? k : 0; fwrite(l + skip, 1, at - skip, stdout); fflush(stdout);
  if (lf >= 0) {
    if (lsize > 0 && lsize + (int64_t)at > lmost) {
      char a[4096], b[4096]; close(lf);
      for (int i = lkeep; i > 0; i--) { snprintf(b, sizeof b, "%s.%d", lpath, i); if (i > 1) snprintf(a, sizeof a, "%s.%d", lpath, i - 1); else snprintf(a, sizeof a, "%s", lpath); rename(a, b); }
      if (lkeep < 1) unlink(lpath); log_open();
    }
    if (lf >= 0) { ssize_t r = write(lf, l, at); if (r > 0) lsize += r; }
  }
  free(l);
}
