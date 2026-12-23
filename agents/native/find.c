// Where programs are. A game opened from the Dock or a desktop icon is given a short PATH that knows nothing of what its
// player installed. So there is one answer for the whole program: what PATH says, then the folders people's programs
// usually live in, then what their login shell would say. Never a relative folder, the one we stand in, or a world's or a
// plugin's. On Windows a program gets the player's own PATH, and port_find reads it.
#ifdef _WIN32
#include <stddef.h>
#include <stdint.h>
size_t ha_path(char *to, size_t room) { if (room) *to = 0; return 0; }
void ha_look(void) {}
int32_t ha_asking(void) { return 0; }
int32_t ha_settle(uint32_t ms) { (void)ms; return 1; }
#else
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <pthread.h>
#include <pwd.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "../../game/native/port.h"
extern char **environ;
#ifdef __APPLE__
#include <TargetConditionals.h>
#endif
#if !defined(__ANDROID__) && !(defined(__APPLE__) && TARGET_OS_IPHONE)
#define HAS_SHELL
#endif

static _Atomic(char *) told;          // the login shell's PATH, once it has said it
static _Atomic int asking;            // 0 never asked, 1 being asked, 2 over

struct list { char *b; size_t n, room; const char *own; char here[PATH_MAX], home[PATH_MAX]; };
static const char *own_home(void) { const char *h = getenv("HOME"); if (h && *h == '/') return h; static _Thread_local char b[4096]; struct passwd p, *r = NULL; static _Thread_local char k[256]; if (getpwuid_r(getuid(), &p, b, sizeof b, &r) || !r || !p.pw_dir || *p.pw_dir != '/') return ""; snprintf(k, sizeof k, "%s", p.pw_dir); return k; }
static int below(const char *p, const char *root, const char *sub) { size_t n = strlen(root), k = strlen(sub); return n > 1 && !strncmp(p, root, n) && !strncmp(p + n, sub, k) && (p[n + k] == 0 || p[n + k] == '/'); }
// A folder joins the list once, if it is there and is nobody else's to fill.
static void add(struct list *l, const char *d, size_t n, int ours) {
  char p[PATH_MAX], real[PATH_MAX]; struct stat s; if (!n || *d != '/' || n >= sizeof p) return; memcpy(p, d, n); p[n] = 0; while (n > 1 && p[n - 1] == '/') p[--n] = 0;
  if (strchr(p, ':') || stat(p, &s) || !S_ISDIR(s.st_mode) || !realpath(p, real)) return;
  if (!ours && s.st_mode & S_IWOTH) return;
  if (!strcmp(real, l->here)) return;
  const char *roots[] = {l->here, l->home}; for (int i = 0; i < 2; i++) if (below(real, roots[i], "/worlds") || below(real, roots[i], "/plugins") || below(real, roots[i], "/.agents")) return;
  for (char *q = l->b; *q;) { size_t k = strcspn(q, ":"); if (k == n && !memcmp(q, p, n)) return; q += k; if (*q) q++; }
  if (l->n + n + 2 > l->room) return;
  if (l->n) l->b[l->n++] = ':';
  memcpy(l->b + l->n, p, n + 1); l->n += n;
}
static void all(struct list *l, const char *path, int ours) { while (path && *path) { size_t k = strcspn(path, ":"); add(l, path, k, ours); path += k; if (*path) path++; } }
static void in(struct list *l, const char *root, const char *sub) { char p[PATH_MAX]; int k = snprintf(p, sizeof p, "%s%s", root, sub); if (*root && k > 0 && k < (int)sizeof p) add(l, p, (size_t)k, 0); }
// Newest first, so 22.9 comes before 22.10 only where it should: numbers count as numbers.
static int newer(const void *x, const void *y) {
  const char *a = *(char *const *)y, *b = *(char *const *)x;
  while (*a && *b) {
    if (*a >= '0' && *a <= '9' && *b >= '0' && *b <= '9') { char *c, *d; unsigned long i = strtoul(a, &c, 10), j = strtoul(b, &d, 10); if (i != j) return i < j ? -1 : 1; a = c; b = d; continue; }
    if (*a != *b) return *a < *b ? -1 : 1;
    a++; b++;
  }
  return *a ? 1 : *b ? -1 : 0;
}
// The folders in `root`, newest first; `root/NAME/sub` is what joins.
static void each(struct list *l, const char *root, const char *sub) {
  char *name[64], p[PATH_MAX]; int n = 0; DIR *d = *root ? opendir(root) : NULL; if (!d) return;
  for (struct dirent *e; n < 64 && (e = readdir(d));) { struct stat s; if (*e->d_name == '.' || snprintf(p, sizeof p, "%s/%s", root, e->d_name) >= (int)sizeof p || lstat(p, &s) || !S_ISDIR(s.st_mode)) continue; if ((name[n] = strdup(e->d_name))) n++; }
  closedir(d); qsort(name, (size_t)n, sizeof *name, newer);
  for (int i = 0; i < n; i++) { if (i < 8 && snprintf(p, sizeof p, "%s/%s", root, name[i]) < (int)sizeof p) { in(l, p, sub); if (!strcmp(sub, "/bin")) in(l, p, ""); } free(name[i]); }
}
static void of(struct list *l, const char *var, const char *usual, const char *sub) { const char *v = getenv(var); char p[PATH_MAX]; if (v && *v == '/') in(l, v, sub); if (snprintf(p, sizeof p, "%s%s", l->own, usual) < (int)sizeof p && *l->own) in(l, p, sub); }
static void each_of(struct list *l, const char *var, const char *usual, const char *mid, const char *sub) {
  const char *v = getenv(var); char p[PATH_MAX]; if (v && *v == '/' && snprintf(p, sizeof p, "%s%s", v, mid) < (int)sizeof p) each(l, p, sub);
  if (*l->own && snprintf(p, sizeof p, "%s%s%s", l->own, usual, mid) < (int)sizeof p) each(l, p, sub);
}
// mise keeps a folder for every tool, and in it one for every version. Its shims come last: they only work where a version was chosen.
static void mise(struct list *l, const char *root) {
  char p[PATH_MAX]; if (snprintf(p, sizeof p, "%s/installs", root) >= (int)sizeof p) return; DIR *d = opendir(p); if (!d) return;
  static const char *const known[] = {"npm-", "claude", "codex", "opencode", "gemini", "pi"};
  char t[PATH_MAX]; if (snprintf(t, sizeof t, "%s/node", p) < (int)sizeof t) each(l, t, "/bin");
  for (struct dirent *e; (e = readdir(d));) for (size_t i = 0; i < sizeof known / sizeof *known; i++) if (!strncmp(e->d_name, known[i], strlen(known[i]))) { if (snprintf(t, sizeof t, "%s/%s", p, e->d_name) < (int)sizeof t) each(l, t, "/bin"); break; }
  closedir(d);
}

// Tests say this. Theirs is a PATH with a stand-in for an agent, or with none, and the real one of whoever runs them would be
// signed in and cost money.
static int only(void) { const char *o = getenv("BLOODCRAFT_ONLY_PATH"); return o && *o && strcmp(o, "0"); }

// The whole list as one PATH. Made anew each time, so what was installed a moment ago is found.
size_t ha_path(char *to, size_t room) {
  if (!room) return 0; *to = 0; struct list *l = calloc(1, sizeof *l); if (!l) return 0; l->b = to; l->room = room; l->own = own_home();
  if (!getcwd(l->here, sizeof l->here)) *l->here = 0;
  const char *g = getenv("BLOODCRAFT_HOME"); if (!g || !realpath(g, l->home)) *l->home = 0;
  all(l, getenv("PATH"), 1);
  if (only()) { size_t n = l->n; free(l); return n; }
  static const char *const mine[] = {"/.local/bin", "/bin", "/.opencode/bin", "/.bun/bin", "/.cargo/bin", "/.deno/bin", "/.npm-global/bin", "/.yarn/bin", "/.local/share/pnpm", "/Library/pnpm", "/.claude/local", "/.nix-profile/bin"};
  static const char *const wide[] = {"/opt/homebrew/bin", "/usr/local/bin", "/home/linuxbrew/.linuxbrew/bin", "/opt/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"};
  for (size_t i = 0; i < sizeof mine / sizeof *mine; i++) in(l, l->own, mine[i]);
  of(l, "VOLTA_HOME", "/.volta", "/bin");
  char m[PATH_MAX]; const char *v = getenv("MISE_DATA_DIR"); if (v && *v == '/') mise(l, v); if (*l->own && snprintf(m, sizeof m, "%s/.local/share/mise", l->own) < (int)sizeof m) mise(l, m);
  each_of(l, "NVM_DIR", "/.nvm", "/versions/node", "/bin");
  each_of(l, "FNM_DIR", "/.local/share/fnm", "/node-versions", "/installation/bin"); each_of(l, "FNM_DIR", "/Library/Application Support/fnm", "/node-versions", "/installation/bin"); each_of(l, "FNM_DIR", "/.fnm", "/node-versions", "/installation/bin");
  each_of(l, "ASDF_DATA_DIR", "/.asdf", "/installs/nodejs", "/bin");
  for (size_t i = 0; i < sizeof wide / sizeof *wide; i++) in(l, wide[i], "");
  of(l, "MISE_DATA_DIR", "/.local/share/mise", "/shims"); of(l, "ASDF_DATA_DIR", "/.asdf", "/shims");
  all(l, atomic_load(&told), 0);
  size_t n = l->n; free(l); return n;
}

// ---- the login shell ----
// Asked once, on a thread of its own, and given up after a few seconds: what a start-up file does or says is not ours to
// wait for. Only what stands between two marks on one line is read, and the marks are new each time.
enum { PATIENCE = 5000 };
static int64_t ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000 + t.tv_nsec / 1000000; }
#ifdef HAS_SHELL
static int speaks(const char *s) { const char *b = s ? strrchr(s, '/') : NULL; if (!b || *s != '/' || access(s, X_OK)) return 0; b++; return !strcmp(b, "zsh") || !strcmp(b, "bash") || !strcmp(b, "fish") || !strcmp(b, "sh") || !strcmp(b, "dash") || !strcmp(b, "ksh"); }
static void *ask(void *none) {
  (void)none; char pw[4096], mark[80], sayit[128]; struct passwd p, *r = NULL; const char *sh = getenv("SHELL"), *home = own_home(); uint64_t x[2] = {0}; int pipes[2] = {-1, -1}, null = -1, seed = open("/dev/urandom", O_RDONLY | O_CLOEXEC); pid_t kid = -1;
  if (!speaks(sh)) { sh = NULL; if (!getpwuid_r(getuid(), &p, pw, sizeof pw, &r) && r && speaks(p.pw_shell)) sh = p.pw_shell; }
  if (seed >= 0) { if (read(seed, x, sizeof x) != (ssize_t)sizeof x) *x = 0; close(seed); }
  int k = snprintf(mark, sizeof mark, "=%016llx%016llx=", (unsigned long long)x[0], (unsigned long long)x[1]); snprintf(sayit, sizeof sayit, "BLOODCRAFT_MARK=%s", mark);
  size_t n = 0, w = 0, got = 0; while (environ[n]) n++;
  char **with = malloc((n + 5) * sizeof *with), *b = malloc(262145);
  if (sh && *x && with && b && (null = open("/dev/null", O_RDWR | O_CLOEXEC)) >= 0 && !pipe(pipes)) {
    fcntl(pipes[0], F_SETFD, FD_CLOEXEC); fcntl(pipes[1], F_SETFD, FD_CLOEXEC); fcntl(pipes[0], F_SETFL, O_NONBLOCK);
    for (size_t i = 0; i < n; i++) if (strncmp(environ[i], "BLOODCRAFT_MARK=", 16) && strncmp(environ[i], "TERM=", 5)) with[w++] = environ[i];
    with[w++] = sayit; with[w++] = "TERM=dumb"; with[w++] = "DISABLE_AUTO_UPDATE=true"; with[w] = NULL;
    char *v[] = {(char *)sh, "-l", "-i", "-c", "printf '\\n%s%s%s\\n' \"$BLOODCRAFT_MARK\" \"$PATH\" \"$BLOODCRAFT_MARK\"", NULL};
#ifdef __APPLE__
    kid = fork();
#else
    kid = vfork(); // as in run.c: nothing but system calls until it is somebody else
#endif
    if (!kid) {
      setsid(); // away from any terminal, and the leader of a group that ends as one
#ifdef __linux__
      prctl(PR_SET_PDEATHSIG, SIGKILL);
#endif
      struct sigaction plain; memset(&plain, 0, sizeof plain); plain.sa_handler = SIG_DFL; for (int s = 1; s < NSIG; s++) if (s != SIGKILL && s != SIGSTOP) sigaction(s, &plain, NULL);
      sigset_t no; sigemptyset(&no); sigprocmask(SIG_SETMASK, &no, NULL);
      setpriority(PRIO_PROCESS, 0, 5); dup2(null, 0); dup2(pipes[1], 1); dup2(null, 2); port_close_from(3);
      if (*home && chdir(home)) _exit(126); execve(sh, v, with); _exit(127);
    }
    close(pipes[1]); pipes[1] = -1;
    for (int64_t until = ms() + PATIENCE; kid > 0 && got < 262144 && ms() < until;) {
      struct pollfd f = {.fd = pipes[0], .events = POLLIN}; if (poll(&f, 1, 100) < 0 && errno != EINTR) break;
      ssize_t c = read(pipes[0], b + got, 262144 - got); if (!c) break; if (c < 0) continue; got += (size_t)c; b[got] = 0;
      for (size_t i = 0; i < got; i++) if (!b[i]) b[i] = ' ';
      char *said = NULL; for (char *a = b; (a = strstr(a, mark)); a += k) { char *from = a + k, *e = strstr(from, mark); if (e && *from == '/' && !memchr(from, '\n', (size_t)(e - from))) { said = strndup(from, (size_t)(e - from)); break; } }
      if (said) { atomic_store(&told, said); break; }
    }
    if (kid > 0) { kill(-kid, SIGKILL); kill(kid, SIGKILL); while (waitpid(kid, NULL, 0) < 0 && errno == EINTR) {} }
  }
  if (null >= 0) close(null); if (pipes[0] >= 0) close(pipes[0]); if (pipes[1] >= 0) close(pipes[1]);
  free(with); free(b); atomic_store(&asking, 2); return NULL;
}
#endif
// Starts asking, unless that was done. Someone in a terminal has their shell's PATH already.
void ha_look(void) {
  int never = 0; if (!atomic_compare_exchange_strong(&asking, &never, 1)) return;
#ifdef HAS_SHELL
  const char *no = getenv("BLOODCRAFT_ASK_SHELL"); int tty = getenv("SHLVL") ? open("/dev/tty", O_RDONLY | O_CLOEXEC | O_NOCTTY) : -1; if (tty >= 0) close(tty);
  if (tty < 0 && !only() && !(no && !strcmp(no, "0"))) {
    pthread_t t; pthread_attr_t a; sigset_t every, old; sigfillset(&every); pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED);
    pthread_sigmask(SIG_SETMASK, &every, &old); int bad = pthread_create(&t, &a, ask, NULL); pthread_sigmask(SIG_SETMASK, &old, NULL); pthread_attr_destroy(&a); if (!bad) return;
  }
#endif
  atomic_store(&asking, 2);
}
int32_t ha_asking(void) { return atomic_load(&asking) == 1; }
// For a program that may wait, never for a frame: 1 once there is nothing more to learn.
int32_t ha_settle(uint32_t most) { ha_look(); for (int64_t until = ms() + most; ha_asking() && ms() < until;) { struct timespec t = {0, 5000000}; nanosleep(&t, NULL); } return !ha_asking(); }
#endif
