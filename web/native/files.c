// The game's folder in a browser: Emscripten's file system in memory, which web/page/play.js fills from the browser's
// storage before the game starts and copies back whenever something in it changed. -1 isn't there, -2 is there already, -3 is no
// folder, -4 is a folder, -5 isn't empty, -9 anything else: see files.blood.
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#define PATH(name, p, n) char name[1024]; if ((n) >= sizeof name) return -9; memcpy(name, p, n); name[n] = 0
static int why(void) { return errno == ENOENT ? -1 : errno == EEXIST ? -2 : errno == ENOTDIR ? -3 : errno == EISDIR ? -4 : errno == ENOTEMPTY ? -5 : -9; }
int32_t hw_look(const uint8_t *p, size_t n, int64_t *out, size_t on) {
  PATH(at, p, n); struct stat s; if (on < 3) return -9; if (stat(at, &s)) return why();
  out[0] = s.st_size; out[1] = (int64_t)s.st_mtim.tv_sec * 1000000000 + s.st_mtim.tv_nsec; out[2] = (int64_t)s.st_ino; return S_ISDIR(s.st_mode);
}
int64_t hw_get(int32_t fd, uint64_t from, uint8_t *o, size_t on) {
  size_t k = 0; while (k < on) { ssize_t r = pread(fd, o + k, on - k, (off_t)(from + k)); if (r < 0) return why(); if (!r) break; k += (size_t)r; } return (int64_t)k;
}
int64_t hw_read(const uint8_t *p, size_t n, uint64_t from, uint8_t *o, size_t on) {
  PATH(at, p, n); int fd = open(at, O_RDONLY); if (fd < 0) return why(); int64_t r = hw_get(fd, from, o, on); close(fd); return r;
}
int64_t hw_put(int32_t fd, const uint8_t *d, size_t dn) {
  size_t k = 0; while (k < dn) { ssize_t r = write(fd, d + k, dn - k); if (r <= 0) return why(); k += (size_t)r; } return (int64_t)k;
}
int32_t hw_open(const uint8_t *p, size_t n, int32_t how) {
  PATH(at, p, n); int fd = open(at, how == 0 ? O_RDONLY : O_RDWR | O_CREAT | (how == 1 ? O_EXCL : O_TRUNC), 0600); return fd < 0 ? why() : fd;
}
int32_t hw_close(int32_t fd) { return close(fd) ? why() : 0; }
int32_t hw_write(const uint8_t *p, size_t n, const uint8_t *d, size_t dn) {
  int fd = hw_open(p, n, 2); if (fd < 0) return fd; int64_t r = hw_put(fd, d, dn); close(fd); return r < 0 ? (int32_t)r : 0;
}
int32_t hw_remove(const uint8_t *p, size_t n) { PATH(at, p, n); return remove(at) ? why() : 0; }
int32_t hw_rename(const uint8_t *p, size_t n, const uint8_t *q, size_t m) { PATH(at, p, n); PATH(to, q, m); return rename(at, to) ? why() : 0; }
int32_t hw_folder(const uint8_t *p, size_t n) {
  PATH(at, p, n);
  for (char *s = at + 1; *s; s++) if (*s == '/') { *s = 0; mkdir(at, 0700); *s = '/'; }
  struct stat s; if (!mkdir(at, 0700)) return 0; return errno == EEXIST && !stat(at, &s) && S_ISDIR(s.st_mode) ? 0 : why();
}
// "f" or "d" and the name, one to a line. Says how long the list is, also when it doesn't fit.
int64_t hw_list(const uint8_t *p, size_t n, uint8_t *o, size_t on) {
  PATH(at, p, n); DIR *d = opendir(at); if (!d) return why(); size_t k = 0;
  for (struct dirent *e; (e = readdir(d));) {
    if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
    size_t l = strlen(e->d_name); if (k + l + 2 <= on) { o[k] = e->d_type == DT_DIR ? 'd' : 'f'; memcpy(o + k + 1, e->d_name, l); o[k + 1 + l] = '\n'; } k += l + 2;
  }
  closedir(d); return (int64_t)k;
}
// Emscripten's would wait for its storage, in the middle of anything. The page looks after that by itself.
int fsync(int fd) { (void)fd; return 0; }
