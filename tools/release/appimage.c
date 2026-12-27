// The first few bytes to run in Bloodcraft's AppImage. The rest of the file is a disk, which the runtime by the AppImage
// project, inside here as it was released, opens with FUSE. Where a computer has no FUSE that runtime only prints advice.
// So we look first, and there have it unpack the disk into a folder only this user can open, which goes away with the game.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <unistd.h>

__asm__(".section .rodata\n.globl rt, rt_end\nrt: .incbin \"" RUNTIME "\"\nrt_end: .byte 0\n.previous\n");
extern const char rt[], rt_end[];

// It takes the device and a helper that may mount: fusermount or fusermount3, owned by root and setuid.
static int fuse(void) {
  if (access("/dev/fuse", R_OK | W_OK)) return 0;
  const char *path = getenv("PATH"); char *all = strdup(path ? path : "/usr/bin:/bin"), *s = all, *d;
  while (all && (d = strsep(&s, ":"))) for (const char *const *n = (const char *const[]){ "fusermount", "fusermount3", NULL }; *n; n++) {
    char f[PATH_MAX]; struct stat st; snprintf(f, sizeof f, "%s/%s", d, *n);
    if (!stat(f, &st) && !st.st_uid && (st.st_mode & S_ISUID) && !access(f, X_OK)) return 1;
  }
  return 0;
}

static int runtime(char **v) {
  int fd = memfd_create("appimage", MFD_CLOEXEC); const char *p = rt;
  while (fd >= 0 && p < rt_end) { ssize_t w = write(fd, p, (size_t)(rt_end - p)); if (w <= 0) break; p += w; }
  if (p == rt_end) fexecve(fd, v, environ);
  perror("Bloodcraft"); return 127;
}

static volatile pid_t game;
static void pass_on(int s) { if (game > 0) kill(game, s); }
static int ends(pid_t p) { int r; while (waitpid(p, &r, 0) < 0) if (errno != EINTR) return 1; return WIFEXITED(r) ? WEXITSTATUS(r) : 128 + WTERMSIG(r); }
static int away(const char *f, const struct stat *s, int t, struct FTW *w) { (void)s; (void)t; (void)w; return remove(f) && errno != ENOENT; }

// A place that may hold programs; /tmp may not, on some computers.
static int room(char *d, size_t n) {
  const char *home = getenv("HOME"), *in[] = { getenv("TMPDIR"), "/tmp", "/var/tmp", home };
  for (int i = 0; i < 4; i++) {
    struct statvfs s; if (!in[i] || statvfs(in[i], &s) || (s.f_flag & ST_NOEXEC)) continue;
    snprintf(d, n, "%s/%sbloodcraft-XXXXXX", in[i], i == 3 ? "." : ""); if (mkdtemp(d)) return 1;
  }
  return 0;
}

int main(int n, char **v) {
  char me[PATH_MAX], d[PATH_MAX], run[PATH_MAX + 32]; ssize_t len = readlink("/proc/self/exe", me, sizeof me - 1);
  if (len < 0) { perror("/proc/self/exe"); return 1; }
  me[len] = 0; setenv("TARGET_APPIMAGE", me, 1);
  if ((n > 1 && !strncmp(v[1], "--appimage-", 11)) || getenv("APPIMAGE_EXTRACT_AND_RUN") || fuse()) return runtime(v);
  if (!room(d, sizeof d)) { fprintf(stderr, "Bloodcraft: nowhere to unpack. Set TMPDIR to a folder on a disk with room.\n"); return 1; }
  struct sigaction a = { .sa_handler = pass_on }; sigaction(SIGTERM, &a, NULL); sigaction(SIGINT, &a, NULL); sigaction(SIGHUP, &a, NULL);
  if (!(game = fork())) {
    int nil = open("/dev/null", O_WRONLY); if (nil >= 0) dup2(nil, 1);
    if (chdir(d)) _exit(1);
    _exit(runtime((char *[]){ v[0], "--appimage-extract", NULL }));
  }
  int r = game < 0 ? 1 : ends(game); snprintf(run, sizeof run, "%s/squashfs-root", d);
  if (r) fprintf(stderr, "Bloodcraft: could not unpack into %s.\n", d);
  else if (!(game = fork())) {
    setenv("APPIMAGE", me, 1); setenv("APPDIR", run, 1); strcat(run, "/AppRun"); v[0] = run;
    execv(run, v); perror(run); _exit(127);
  } else r = game < 0 ? 1 : ends(game);
  game = 0; nftw(d, away, 16, FTW_DEPTH | FTW_PHYS | FTW_MOUNT); return r;
}
