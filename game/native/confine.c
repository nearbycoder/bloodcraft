// Walls around a plugin build. The compiler already refuses plugin code that reaches for files, the
// network or raw memory, even in code it runs while compiling. Plugins may come from another
// machine, though, so a build also can't touch anything it has no use for if the compiler is wrong.
// Windows has no such walls; plug_win.h starts its builds and limits their time and memory.
#ifndef _WIN32
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/prctl.h>
#include "landlock.h"
#endif

#ifdef LANDLOCK_ACCESS_NET_CONNECT_TCP
#define LOOK (LANDLOCK_ACCESS_FS_EXECUTE | LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_READ_DIR)
#define FILES (LANDLOCK_ACCESS_FS_EXECUTE | LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_WRITE_FILE | LANDLOCK_ACCESS_FS_TRUNCATE)
static void let(int set, const char *path, uint64_t what) {
  struct landlock_path_beneath_attr a = {.allowed_access = what, .parent_fd = open(path, O_PATH | O_CLOEXEC)}; struct stat s; if (a.parent_fd < 0) return;
  if (!fstat(a.parent_fd, &s) && !S_ISDIR(s.st_mode)) a.allowed_access &= FILES;
  syscall(SYS_landlock_add_rule, set, LANDLOCK_RULE_PATH_BENEATH, &a, 0); close(a.parent_fd);
}
// Only what is there can be let in, and the compiler wants its cache: on a computer that is new to Blood, make it first.
static void make_in(const char *home, const char *sub) { char p[4096]; if (snprintf(p, sizeof p, "%s%s", home, sub) < (int)sizeof p) mkdir(p, 0700); }
static void let_in(int set, const char *home, const char *sub, uint64_t what) { char p[4096]; if (snprintf(p, sizeof p, "%s%s", home, sub) < (int)sizeof p) let(set, p, what); }
// The compiler may stand anywhere, such as beside a server somebody unpacked at home. Its own files may be read, and nothing else beside them.
static void let_compiler(int set) {
  char p[4096], real[PATH_MAX]; const char *path = getenv("PATH");
  while (path && *path) {
    size_t n = strcspn(path, ":"); int k = snprintf(p, sizeof p, "%.*s/blood", (int)n, path); path += n; if (*path) path++;
    if (!n || k >= (int)sizeof p || access(p, X_OK) || !realpath(p, real)) continue;
    let(set, real, LOOK); *strrchr(real, '/') = 0; let_in(set, real, "/std-store", LOOK); let_in(set, real, "/share", LOOK); return;
  }
}
#endif

// Call in the child, after the fork, in the folder it works in. Everything it starts is held too.
// 1 when the kernel holds it, 0 when this kernel can't: then only the compiler's own rules stand.
int hp_confine(const char *home) {
  struct rlimit cpu = {600, 600}, size = {1u << 30, 1u << 30}, mem = {8ull << 30, 8ull << 30};
  setrlimit(RLIMIT_CPU, &cpu); setrlimit(RLIMIT_FSIZE, &size); setrlimit(RLIMIT_AS, &mem);
#ifdef __linux__
  if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) return 0;
#endif
#ifdef LANDLOCK_ACCESS_NET_CONNECT_TCP
  long abi = syscall(SYS_landlock_create_ruleset, NULL, 0, LANDLOCK_CREATE_RULESET_VERSION); if (abi < 3) return 0;
  uint64_t all = (LANDLOCK_ACCESS_FS_TRUNCATE << 1) - 1;
  struct landlock_ruleset_attr r = {.handled_access_fs = all};
#ifdef LANDLOCK_ACCESS_FS_RESOLVE_UNIX
  // No talking to other programs' sockets: the desktop session, a container service, the game itself.
  if (abi >= 9) r.handled_access_fs |= LANDLOCK_ACCESS_FS_RESOLVE_UNIX;
#endif
  if (abi >= 4) r.handled_access_net = LANDLOCK_ACCESS_NET_BIND_TCP | LANDLOCK_ACCESS_NET_CONNECT_TCP;
#ifdef LANDLOCK_SCOPE_SIGNAL
  if (abi >= 6) r.scoped = LANDLOCK_SCOPE_ABSTRACT_UNIX_SOCKET | LANDLOCK_SCOPE_SIGNAL;
#endif
  int set = (int)syscall(SYS_landlock_create_ruleset, &r, sizeof r, 0); if (set < 0) return 0;
  const char *look[] = {"/usr", "/lib", "/lib64", "/bin", "/sbin", "/etc", "/opt", "/nix"};
  for (unsigned i = 0; i < sizeof look / sizeof *look; i++) let(set, look[i], LOOK);
  const char *dev[] = {"/dev/null", "/dev/zero", "/dev/urandom", "/dev/random"};
  for (unsigned i = 0; i < 4; i++) let(set, dev[i], FILES);
  if (home && *home) { make_in(home, "/.cache"); make_in(home, "/.cache/blood"); let_in(set, home, "/.blood", LOOK); let_in(set, home, "/.cache/blood", all); }
  let_compiler(set);
  let(set, ".", all); setenv("TMPDIR", ".", 1);
  long bad = syscall(SYS_landlock_restrict_self, set, 0); close(set); return !bad;
#else
  return 0;
#endif
}
#else
typedef int confine_is_not_for_windows;
#endif
