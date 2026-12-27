// tunnel.c on Windows: the same promises with that system's own means. The helper runs in a job that ends with the game,
// also when the game crashes. The door is a local socket as elsewhere. Windows asks the socket's own list of who may use it,
// and lets everybody walk past the folder's, so the list is checked on the door itself before anyone is told of it.
#pragma once
typedef const uint8_t *B;
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }
static int32_t give(const char *t, uint8_t *b, size_t n) { size_t k = strlen(t); if (k > n) return 0; memcpy(b, t, k); return (int32_t)k; }
static uint64_t ms(void) { return GetTickCount64(); }
static int runs(const char *p) { size_t n = strlen(p); return n > 4 && !_stricmp(p + n - 4, ".exe") && !access(p, X_OK); }
static char *beside(char *o, size_t n, const char *name) { char me[8192]; ssize_t k = port_self(me, sizeof me - 1); if (k <= 0) return NULL; me[k] = 0; char *s = strrchr(me, '/'); if (!s) return NULL; *s = 0; snprintf(o, n, "%s/%s", me, name); return o; }
int32_t hs_tube_find(uint8_t *b, size_t n) {
  char p[8300]; const char *o = getenv("BLOODCRAFT_TAILCAT"); if (o && *o) return runs(o) ? give(o, b, n) : 0;
  if (beside(p, sizeof p, "tailcat.exe") && runs(p)) return give(p, b, n);
  return port_find("tailcat", ".exe", p, sizeof p) && runs(p) ? give(p, b, n) : 0;
}
int32_t hs_tube_fetcher(uint8_t *b, size_t n) { (void)b; (void)n; return 0; } // it comes with the game
int32_t hs_tube_copy(void) { char p[8300]; return beside(p, sizeof p, "../workspace.blood") && !access(p, 0) ? 6 : 2; }

// ---- a folder only this user can open ----
static int join(wchar_t *o, const wchar_t *a, const wchar_t *b) { return swprintf(o, 4200, L"%ls\\%ls", a, b) > 0; }
static void empty(const wchar_t *at, int deep) {
  wchar_t p[4200]; WIN32_FIND_DATAW e; join(p, at, L"*"); HANDLE d = FindFirstFileW(p, &e); if (d == INVALID_HANDLE_VALUE) return;
  do {
    if (!wcscmp(e.cFileName, L".") || !wcscmp(e.cFileName, L"..") || !join(p, at, e.cFileName)) continue;
    if (!(e.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) { DeleteFileW(p); continue; }
    if (!(e.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) && deep) empty(p, deep - 1);
    RemoveDirectoryW(p);
  } while (FindNextFileW(d, &e));
  FindClose(d);
}
static int top(wchar_t *w) { DWORD k = GetEnvironmentVariableW(L"LOCALAPPDATA", w, 3000); return k && k < 3000; }
static void sweep(void) {
  wchar_t w[4200], p[4200]; WIN32_FIND_DATAW e; if (!top(w) || !join(p, w, L"bloodcraft-far-*")) return;
  HANDLE d = FindFirstFileW(p, &e); if (d == INVALID_HANDLE_VALUE) return;
  do {
    int pid; if (swscanf(e.cFileName, L"bloodcraft-far-%d-", &pid) != 1 || pid <= 0 || !(e.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || e.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) continue;
    HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, (DWORD)pid); int on = h ? WaitForSingleObject(h, 0) == WAIT_TIMEOUT : GetLastError() != ERROR_INVALID_PARAMETER; if (h) CloseHandle(h);
    if (!on && join(p, w, e.cFileName)) { empty(p, 6); RemoveDirectoryW(p); }
  } while (FindNextFileW(d, &e));
  FindClose(d);
}
int32_t hs_tube_room(uint8_t *b, size_t n) {
  wchar_t w[4200], p[4200]; char q[8300]; if (!top(w)) return 0; sweep();
  for (int i = 0; i < 8; i++) {
    unsigned r; if (port_random(&r, sizeof r) != sizeof r) return 0;
    swprintf(p, 4200, L"%ls\\bloodcraft-far-%d-%08x", w, getpid(), r); if (GetFileAttributesW(p) != INVALID_FILE_ATTRIBUTES || !port_narrow(p, q, sizeof q)) continue;
    if (port_vault(q)) return give(q, b, n);
  }
  return 0;
}
// A folder stays as long as a program stands in it, and a helper told to stop has a moment left. So these are tried again.
static wchar_t *late[32];
static int tidy(void) {
  int left = 0;
  for (int i = 0; i < 32; i++) if (late[i]) { empty(late[i], 6); if (RemoveDirectoryW(late[i]) || GetLastError() == ERROR_FILE_NOT_FOUND) { free(late[i]); late[i] = NULL; } else left++; }
  return left;
}
void hs_tube_unroom(B d, size_t dn) {
  char p[4096]; wchar_t w[4200]; cstr(p, sizeof p, d, dn); if (!strstr(p, "/bloodcraft-far-") || !port_wide(p, w, 4200)) return;
  for (int i = 0; i < 32; i++) if (!late[i]) { late[i] = _wcsdup(w); break; }
  tidy();
}
int32_t hs_tube_hide(B at, size_t an, B b, size_t n) { char p[4096]; return port_hide(cstr(p, sizeof p, at, an), b, n); }
int32_t hs_tube_vault(B at, size_t an) { char p[4096]; return port_vault(cstr(p, sizeof p, at, an)); }
int32_t hs_tube_hidden(B at, size_t an) { char p[4096]; return port_hidden(cstr(p, sizeof p, at, an)); }

// ---- the helper ----
static struct tube { int child, out, code; uint64_t kill_at; } tube[16]; // child -1: over, and somebody has yet to ask
static void tend(void) {
  char bin[4096]; static uint64_t at; if (ms() >= at) at = ms() + (tidy() ? 200 : 0);
  for (int i = 0; i < 16; i++) if (tube[i].child > 0) {
    if (tube[i].kill_at) while (read(tube[i].out, bin, sizeof bin) > 0) {}
    int code; if (port_over(tube[i].child, &code)) { tube[i].code = code; tube[i].child = -1; if (tube[i].kill_at) { close(tube[i].out); tube[i] = (struct tube){0}; } continue; }
    // There is no asking a program without a window or a console to end. This one has nothing to lose by it.
    if (tube[i].kill_at && ms() >= tube[i].kill_at) port_end(tube[i].child);
  }
}
// What it may know of our environment, as in tunnel.c, and what no program on Windows can do without.
static const char *const lets[] = {"HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "ALL_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR", "SystemRoot", "SystemDrive"};
static const char *const trial[] = {"TS_DEBUG_TAILCAT_LOCAL_DERP", "TS_DEBUG_ALWAYS_USE_DERP"};
static const char *const homes[] = {"USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP"};
int32_t hs_tube_start(B prog, size_t pn, B room, size_t rn, B args, size_t an) {
  tend(); int k = 0; while (k < 16 && tube[k].child) k++; if (k == 16) return 0;
  char p[8300], d[4096], a[4096], *v[24], *e[20], one[20][4200]; int n = 0, m = 0, out = -1; if (an >= sizeof a) return 0; cstr(p, sizeof p, prog, pn); cstr(d, sizeof d, room, rn); cstr(a, sizeof a, args, an);
  v[n++] = "tailcat"; for (char *s = a; s && n < 23;) { v[n++] = s; s = strchr(s, 1); if (s) *s++ = 0; } v[n] = NULL;
#define SAY(name, value) (snprintf(one[m], sizeof one[m], "%s=%s", name, value), e[m] = one[m], m++)
  for (size_t i = 0; i < sizeof lets / sizeof *lets; i++) { const char *g = getenv(lets[i]); if (g && *g && strlen(g) < 4000) SAY(lets[i], g); }
  if (getenv("BLOODCRAFT_FAR_TRIAL")) for (int i = 0; i < 2; i++) { const char *g = getenv(trial[i]); if (g && *g && strlen(g) < 4000) SAY(trial[i], g); }
  for (size_t i = 0; i < sizeof homes / sizeof *homes; i++) SAY(homes[i], d);
  const char *sys = getenv("SystemRoot"); char path[600]; snprintf(path, sizeof path, "%.500s\\System32", sys ? sys : "C:\\Windows"); SAY("PATH", path); e[m] = NULL;
#undef SAY
  int c = port_start(p, v, e, 0, d, NULL, NULL, &out, 0); if (!c) return 0;
  tube[k] = (struct tube){.child = c, .out = out}; return k + 1;
}
static struct tube *of(int32_t h) { return h > 0 && h <= 16 && tube[h - 1].child ? tube + h - 1 : NULL; }
int32_t hs_tube_read(int32_t h, uint8_t *b, size_t n) { struct tube *t = of(h); if (!t) return -1; ssize_t r = read(t->out, b, n); if (r > 0) return (int32_t)r; return r < 0 && (errno == EAGAIN || errno == EINTR) ? 0 : -1; }
int32_t hs_tube_over(int32_t h) { tend(); struct tube *t = of(h); return !t ? 254 : t->child > 0 ? -1 : t->code; }
int32_t hs_tube_pid(int32_t h) { struct tube *t = of(h); return t && t->child > 0 ? port_child_pid(t->child) : 0; }
void hs_tube_stop(int32_t h, uint32_t wait) {
  struct tube *t = of(h); if (!t) return;
  if (t->child < 0) { close(t->out); *t = (struct tube){0}; return; }
  t->kill_at = ms() + wait; if (!t->kill_at) t->kill_at = 1; tend();
}
void hs_tube_tend(void) { tend(); }
void hs_tube_end(void) {
  for (uint64_t t0 = ms(); ms() - t0 < 900;) { tend(); int left = 0; for (int i = 0; i < 16; i++) left += tube[i].child > 0 && tube[i].kill_at; if (!left) break; Sleep(10); }
  int code; for (int i = 0; i < 16; i++) if (tube[i].child > 0) port_end(tube[i].child);
  for (int i = 0; i < 16; i++) for (int k = 0; k < 100 && tube[i].child > 0 && !port_over(tube[i].child, &code); k++) Sleep(10);
  for (int k = 0; k < 50 && tidy(); k++) Sleep(10);
}

// ---- the door its visitors come through ----
int32_t hs_tube_door(B room, size_t n) {
  struct sockaddr_un a = {.sun_family = AF_UNIX}; char d[4096]; cstr(d, sizeof d, room, n); if (snprintf(a.sun_path, sizeof a.sun_path, "%s/door", d) >= (int)sizeof a.sun_path) return -1;
  int f = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0); struct stat s; if (f < 0) return -1;
  // It must be ours alone before it lets anyone in.
  if (bind(f, (void *)&a, sizeof a) || lstat(a.sun_path, &s) || !S_ISSOCK(s.st_mode) || s.st_mode & 077 || s.st_uid != getuid() || listen(f, 16)) { close(f); return -1; }
  return f;
}
int32_t hs_tube_visitor(int32_t door, int32_t h) {
  struct tube *t = of(h);
  for (int i = 0; i < 8; i++) {
    int f = door < 0 ? -1 : accept4(door, NULL, NULL, SOCK_NONBLOCK | SOCK_CLOEXEC); if (f < 0) return -1;
    // We still hold the helper's process, so nobody else can have been given its number.
    pid_t pid; uid_t uid; if (t && t->child > 0 && !port_peer(f, &pid, &uid) && uid == getuid() && pid == port_child_pid(t->child)) return f;
    close(f);
  }
  return -1;
}
int32_t hs_tube_trial(void) { return getenv("BLOODCRAFT_FAR_TRIAL") != NULL; }
int32_t hs_tube_tty(void) { return _isatty(2); }
