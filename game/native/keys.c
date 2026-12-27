// Random numbers and the few small files only their owner may read: keys, and the servers a player
// has met. None of them is opened through a link somebody left in its place.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#if !defined __APPLE__ && !defined _WIN32
#include <sys/random.h>
#endif
#include "port.h"

typedef const uint8_t *B;
static int path_of(char *o, size_t cap, B p, size_t n) { if (n >= cap || memchr(p, 0, n)) return 0; memcpy(o, p, n); o[n] = 0; return 1; }
static int ours(int f, struct stat *st) { return !fstat(f, st) && S_ISREG(st->st_mode) && st->st_uid == geteuid(); }

// A machine without random numbers can't keep a secret, so this never returns without them.
int32_t hn_random(uint8_t *b, size_t n) {
#ifdef __APPLE__
  arc4random_buf(b, n); // never fails
#else
  for (size_t g = 0; g < n;) { ssize_t r = getrandom(b + g, n - g, 0); if (r < 0 && errno != EINTR) { fprintf(stderr, "bloodcraft: this machine gives no random numbers\n"); abort(); } if (r > 0) g += (size_t)r; }
#endif
  return (int32_t)n;
}
// Reads a secret of exactly n bytes, or makes one. 1 on success.
int32_t hn_secret(B p, size_t pn, uint8_t *b, size_t n) {
  char s[4096]; if (!path_of(s, sizeof s, p, pn)) return 0;
  int f = open(s, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK); struct stat st;
  if (f >= 0) {
    int ok = ours(f, &st) && (size_t)st.st_size == n && read(f, b, n) == (ssize_t)n;
    if (ok && st.st_mode & 077 && fchmod(f, 0600)) ok = 0;
    close(f); if (!ok) fprintf(stderr, "bloodcraft: %s is not a key of yours; move it away to get a new one\n", s); return ok;
  }
  if (errno != ENOENT) { fprintf(stderr, "bloodcraft: can't read %s\n", s); return 0; }
  hn_random(b, n);
  f = open(s, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600); if (f < 0) return 0;
  int ok = write(f, b, n) == (ssize_t)n && !fsync(f); close(f); if (!ok) unlink(s); return ok;
}
// The last n bytes of a small file, or 0 when there is none.
int32_t hn_recall(B p, size_t pn, uint8_t *b, size_t n) {
  char s[4096]; if (!path_of(s, sizeof s, p, pn)) return 0; int f = open(s, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK); if (f < 0) return 0;
  struct stat st; ssize_t r = 0; if (ours(f, &st)) { off_t at = st.st_size > (off_t)n ? st.st_size - (off_t)n : 0; r = pread(f, b, n, at); } close(f); return r > 0 ? (int32_t)r : 0;
}
// Adds a line at the end.
int32_t hn_note(B p, size_t pn, B l, size_t n) {
  char s[4096]; if (!path_of(s, sizeof s, p, pn)) return 0; int f = open(s, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK, 0600); if (f < 0) return 0;
  struct stat st; int ok = ours(f, &st) && write(f, l, n) == (ssize_t)n; close(f); return ok;
}
// Adds a line with the time to a log. At four megabytes it becomes NAME.1 and a new one begins.
int32_t hn_log(B p, size_t pn, B l, size_t n) {
  char s[4096], old[4104], b[640]; struct stat st; time_t now = time(NULL); struct tm t; if (!path_of(s, sizeof s, p, pn) || !gmtime_r(&now, &t)) return 0;
  if (!lstat(s, &st) && S_ISREG(st.st_mode) && st.st_size > 4 << 20) { snprintf(old, sizeof old, "%s.1", s); rename(s, old); }
  size_t k = strftime(b, sizeof b, "%Y-%m-%d %H:%M:%SZ  ", &t); if (n > sizeof b - k - 1) n = sizeof b - k - 1; memcpy(b + k, l, n); b[k + n] = '\n';
  return hn_note(p, pn, (B)b, k + n + 1);
}
