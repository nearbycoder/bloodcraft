// The first half of run.c on Windows. What it stands on is game/native/port_win.c, which both programs link.
#include "../../game/native/port.h"

typedef const uint8_t *B;
static int text(char *to, size_t room, B s, size_t n) { if (n >= room || memchr(s, 0, n)) { *to = 0; return -1; } memcpy(to, s, n); to[n] = 0; return 0; }

// npm puts a NAME.cmd in the PATH that starts the program itself. Such a file is never run: the command line behind it
// reads its arguments again as commands, and what people say in the game is among them. The program is read out of it.
static int behind(const char *cmd, char *prog, size_t pn, char *script, size_t sn) {
  char b[8192], at[4200]; int f = open(cmd, O_RDONLY); if (f < 0) return 0; ssize_t k = read(f, b, sizeof b - 1); close(f); if (k <= 0) return 0; b[k] = 0;
  char *all = strstr(b, "%*"), *q = NULL, *s = b; if (!all) return 0; *all = 0;
  while ((s = strstr(s, "\"%"))) { if (!strncmp(s, "\"%dp0%\\", 7)) q = s + 7; else if (!strncmp(s, "\"%~dp0\\", 7)) q = s + 7; s += 2; }
  char *e = q ? strchr(q, '"') : NULL, *dir = strrchr(cmd, '/'); if (!e || !dir) return 0; *e = 0;
  snprintf(at, sizeof at, "%.*s/%s", (int)(dir - cmd), cmd, q); if (access(at, X_OK)) return 0;
  size_t n = strlen(at); if (n > 4 && !_stricmp(at + n - 4, ".exe")) { snprintf(prog, pn, "%s", at); return 1; }
  if (n < 4 || (_stricmp(at + n - 3, ".js") && _stricmp(at + n - 4, ".mjs") && _stricmp(at + n - 4, ".cjs"))) return 0;
  snprintf(script, sn, "%s", at); snprintf(prog, pn, "%.*s/node.exe", (int)(dir - cmd), cmd); return !access(prog, X_OK) || port_find("node", ".exe", prog, pn);
}
// Where a program is: as given if it has a slash, or else in our PATH. `script` is what it must be handed first.
static int find(const char *name, char *prog, size_t pn, char *script, size_t sn) {
  char t[4200]; size_t n = strlen(name); *script = 0; if (!n) return 0;
  if (!strpbrk(name, "/\\")) return port_find(name, ".exe", prog, pn) || (port_find(name, ".cmd", t, sizeof t) && behind(t, prog, pn, script, sn));
  if (n > 4 && !_stricmp(name + n - 4, ".exe")) { snprintf(prog, pn, "%s", name); return !access(prog, X_OK); }
  snprintf(prog, pn, "%s.exe", name); if (!access(prog, X_OK)) return 1;
  snprintf(t, sizeof t, "%s%s", name, n > 4 && !_stricmp(name + n - 4, ".cmd") ? "" : ".cmd"); for (char *c = t; *c; c++) if (*c == '\\') *c = '/';
  return !access(t, X_OK) && behind(t, prog, pn, script, sn);
}

// As in run.c. Everything a program starts ends with it here, so there is no difference in `group`; and it ends when we do.
int32_t ha_start(B dir, size_t dn, B args, size_t an, B env, size_t en, B log, size_t ln, B in, size_t in_n, uint32_t group) {
  char d[4096], l[4096], i[4096], prog[4200], script[4200]; (void)group; if (in_n == 1 && *in == '|') return -1; if (text(d, sizeof d, dir, dn) || text(l, sizeof l, log, ln) || text(i, sizeof i, in, in_n) || memchr(args, 0, an) || memchr(env, 0, en)) return -1;
  char *v[130], *e[64], *a = malloc(an + 1), *q = malloc(en + 1); int n = 0, m = 0, c = 0; if (!a || !q) { free(a); free(q); return -1; }
  memcpy(a, args, an); a[an] = 0; memcpy(q, env, en); q[en] = 0;
  for (char *p = a; p && n < 127;) { v[n++] = p; p = strchr(p, 1); if (p) *p++ = 0; } v[n] = NULL;
  for (char *p = q; p && m < 63;) { e[m++] = p; p = strchr(p, 1); if (p) *p++ = 0; } e[m] = NULL;
  if (find(v[0], prog, sizeof prog, script, sizeof script)) {
    if (*script) { memmove(v + 2, v + 1, (size_t)n * sizeof *v); v[1] = script; }
    unlink(l); c = port_start(prog, v, e, 1, d, i[0] ? i : NULL, l, NULL, 0);
  }
  free(a); free(q); return c ? c : -1;
}
int32_t ha_waits(void) { return 0; }
int32_t ha_feed(B data, size_t n) { (void)data; (void)n; return 0; } // none is ever left waiting there
int32_t ha_done(int32_t c) { int code; return port_over(c, &code) ? code : -1; }
// Windows has no way to ask a program without a window to end, so it is ended the first time.
void ha_stop(int32_t c, uint32_t group, uint32_t hard) { (void)group; (void)hard; port_end(c); }
int32_t ha_tail(B path, size_t pn, uint64_t at, uint8_t *b, size_t n) {
  char f[4096]; if (text(f, sizeof f, path, pn)) return 0; int h = open(f, O_RDONLY); if (h < 0) return 0;
  ssize_t r = pread(h, b, n, at); close(h); return r < 0 ? 0 : (int32_t)r;
}
int32_t ha_secret(B path, size_t pn, B data, size_t n) { char f[4096]; return !text(f, sizeof f, path, pn) && port_hide(f, data, n); }
int32_t ha_note(B path, size_t pn, B data, size_t n) {
  char f[4096]; struct stat s; if (text(f, sizeof f, path, pn) || stat(f, &s) || s.st_size >= 200000) return 0; int h = open(f, O_WRONLY | O_APPEND); if (h < 0) return 0;
  int ok = write(h, data, (unsigned)n) == (int)n; close(h); return ok;
}
int32_t ha_folder(B path, size_t pn) { char f[4096]; return !text(f, sizeof f, path, pn) && port_vault(f); }
int32_t ha_open_to_others(B path, size_t pn) { char f[4096]; return !text(f, sizeof f, path, pn) && !access(f, X_OK) && !port_hidden(f); }
int32_t ha_have(B name, size_t nn) { char f[4096], prog[4200], script[4200]; return !text(f, sizeof f, name, nn) && find(f, prog, sizeof prog, script, sizeof script); }
int32_t ha_here(B name, size_t nn) { return ha_have(name, nn); }
int32_t ha_which(B name, size_t nn, uint8_t *to, size_t room) {
  char f[4096], prog[4200], script[4200]; struct stat s; if (text(f, sizeof f, name, nn) || !find(f, prog, sizeof prog, script, sizeof script)) return 0;
  const char *it = *script ? script : prog; if (stat(it, &s)) return 0; // winget puts links on the path, and an update changes what they lead to
  int k = snprintf((char *)to, room, "%s %lld %lld 0", it, (long long)s.st_size, (long long)s.st_changed); return k > 0 && k < (int)room ? k : 0;
}
int32_t ha_listens(uint32_t port) { (void)port; return 0; } // a closed port takes seconds to say so there
int32_t ha_alone(void) { return 0; } // we would have ended with the game
static void sockets(void) { static int begun; WSADATA d; if (!begun) begun = !WSAStartup(MAKEWORD(2, 2), &d); }
