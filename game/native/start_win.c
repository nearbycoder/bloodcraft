// What tools/Bloodcraft.sh does elsewhere, before `main`: Windows starts the game itself and no script. It gets the
// player's folder ready, %LOCALAPPDATA%\Bloodcraft, and tells Blood where things are by the same variables.
//
// Started by a double-click there is nobody to read what the game says. So the first copy starts a second, writes down
// what that one says, waits, and shows the last of it if the game stops unexpectedly. Empty on every other system.
#ifdef _WIN32
#include "port_win.h"
#include <process.h>
#include <shellapi.h>
#include <winioctl.h>
typedef wchar_t W[2048];
static W here, home; // the program's folder and the player's

static int join(wchar_t *o, const wchar_t *a, const wchar_t *b) { return swprintf(o, 2048, L"%ls\\%ls", a, b) > 0; }
static DWORD what(const wchar_t *p) { return GetFileAttributesW(p); }
static int is_there(const wchar_t *p) { return what(p) != INVALID_FILE_ATTRIBUTES; }
static int is_dir(const wchar_t *p) { DWORD a = what(p); return a != INVALID_FILE_ATTRIBUTES && a & FILE_ATTRIBUTE_DIRECTORY; }
static void make_dirs(const wchar_t *p) { W t; wcscpy_s(t, 2048, p); for (wchar_t *c = t + 3; *c; c++) if (*c == '\\') { *c = 0; CreateDirectoryW(t, NULL); *c = '\\'; } CreateDirectoryW(t, NULL); }

// ---- whole trees, a file being a small one ----
typedef int (*Each)(const wchar_t *a, const wchar_t *b);
static int walk(const wchar_t *a, const wchar_t *b, Each f) { // until one says no
  W p, q; WIN32_FIND_DATAW e; join(p, a, L"*"); HANDLE h = FindFirstFileW(p, &e); int ok = 1; if (h == INVALID_HANDLE_VALUE) return 1;
  do { if (wcscmp(e.cFileName, L".") && wcscmp(e.cFileName, L"..")) { join(p, a, e.cFileName); join(q, b, e.cFileName); ok = f(p, q); } } while (ok && FindNextFileW(h, &e));
  FindClose(h); return ok;
}
static int other_has(const wchar_t *a, const wchar_t *b) { (void)a; return is_there(b); }
static int same(const wchar_t *a, const wchar_t *b) {
  if (!is_there(a) || !is_there(b) || is_dir(a) != is_dir(b)) return 0;
  if (is_dir(a)) return walk(a, b, same) && walk(b, a, other_has);
  HANDLE f[2]; DWORD k[2] = {0, 0}; char t[2][16384]; int ok = 1; f[0] = CreateFileW(a, GENERIC_READ, 7, NULL, OPEN_EXISTING, 0, NULL); f[1] = CreateFileW(b, GENERIC_READ, 7, NULL, OPEN_EXISTING, 0, NULL);
  do { for (int i = 0; i < 2; i++) if (f[i] == INVALID_HANDLE_VALUE || !ReadFile(f[i], t[i], sizeof t[i], &k[i], NULL)) ok = 0; ok = ok && k[0] == k[1] && !memcmp(t[0], t[1], k[0]); } while (ok && k[0]);
  for (int i = 0; i < 2; i++) if (f[i] != INVALID_HANDLE_VALUE) CloseHandle(f[i]);
  return ok;
}
static int copy(const wchar_t *a, const wchar_t *b) { if (!is_dir(a)) { if (CopyFileW(a, b, FALSE)) { SetFileAttributesW(b, FILE_ATTRIBUTE_NORMAL); } return 1; } CreateDirectoryW(b, NULL); return walk(a, b, copy); }
static int drop(const wchar_t *a, const wchar_t *unused) {
  (void)unused; DWORD k = what(a); if (k == INVALID_FILE_ATTRIBUTES) return 1;
  if (!(k & FILE_ATTRIBUTE_DIRECTORY)) { DeleteFileW(a); return 1; }
  if (!(k & FILE_ATTRIBUTE_REPARSE_POINT)) walk(a, a, drop); // of a link only the link goes, never what it leads to
  RemoveDirectoryW(a); return 1;
}
// The plugins, shaders and skins that come with the game are the player's to change. New versions replace only those they
// left alone, and ones they deleted stay deleted.
static const wchar_t *mine_in, *old_in;
static int hand_one(const wchar_t *f, const wchar_t *unused) {
  (void)unused; W old, mine; const wchar_t *n = wcsrchr(f, '\\') + 1; join(old, old_in, n); join(mine, mine_in, n); if (same(f, old)) return 1;
  if (!is_there(old)) { if (!is_there(mine)) copy(f, mine); } else if (is_there(mine) && same(old, mine)) { drop(mine, NULL); copy(f, mine); }
  drop(old, NULL); copy(f, old); return 1;
}
static void hand_over(const wchar_t *kind, const wchar_t *shipped) { W from, to, was; join(from, here, kind); join(to, home, kind); join(was, home, shipped); mine_in = to; old_in = was; walk(from, from, hand_one); }

// ---- links ----
// A junction, which needs no rights, unlike the links Windows calls symbolic. Where there can be none, a copy.
static int junction(const wchar_t *to, const wchar_t *at) {
  struct { DWORD tag; WORD len, zero, sub_at, sub_len, name_at, name_len; wchar_t path[2100]; } r; W real; swprintf(real, 2048, L"\\??\\%ls", to); size_t a = wcslen(real), b = wcslen(to); if (a + b + 2 > 2100) return 0;
  memset(&r, 0, sizeof r); r.tag = IO_REPARSE_TAG_MOUNT_POINT; r.sub_len = (WORD)(a * 2); r.name_at = (WORD)(a * 2 + 2); r.name_len = (WORD)(b * 2); memcpy(r.path, real, a * 2); memcpy(r.path + a + 1, to, b * 2); r.len = (WORD)(8 + (a + b + 2) * 2);
  if (!CreateDirectoryW(at, NULL)) return 0;
  HANDLE h = CreateFileW(at, GENERIC_WRITE, 0, NULL, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, NULL); DWORD k; int ok = h != INVALID_HANDLE_VALUE && DeviceIoControl(h, FSCTL_SET_REPARSE_POINT, &r, 8u + r.len, NULL, 0, &k, NULL);
  if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
  if (!ok) RemoveDirectoryW(at);
  return ok;
}
static void lead(const wchar_t *kind) { // follows the program's folder when it moves
  W to, at, note, was = L""; join(to, here, kind); join(at, home, kind); swprintf(note, 2048, L"%ls\\.shipped\\.at-%ls", home, kind); if (!is_dir(to)) return;
  HANDLE h = CreateFileW(note, GENERIC_READ, 7, NULL, OPEN_EXISTING, 0, NULL); DWORD k = 0; if (h != INVALID_HANDLE_VALUE) { if (!ReadFile(h, was, sizeof was - 2, &k, NULL)) k = 0; was[k / 2] = 0; CloseHandle(h); }
  int link = is_dir(at) && what(at) & FILE_ATTRIBUTE_REPARSE_POINT; if (is_there(at) && !k && !link) return; // the player's own
  if (link && !wcscmp(was, to)) return;
  if (!link && is_there(at) && !wcscmp(was, to) && same(to, at)) return;
  drop(at, NULL); if (!junction(to, at)) copy(to, at);
  h = CreateFileW(note, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL); if (h != INVALID_HANDLE_VALUE) { WriteFile(h, to, (DWORD)wcslen(to) * 2, &k, NULL); CloseHandle(h); }
}

// ---- starting ----
static int given(const wchar_t *name, wchar_t *o) { DWORD k = GetEnvironmentVariableW(name, o, 2048); return k > 0 && k < 2048; }
static void set(const wchar_t *name, const wchar_t *v) { W t; wcscpy_s(t, 2048, v); for (wchar_t *c = t; *c; c++) if (*c == '\\') *c = '/'; _wputenv_s(name, t); }
static int asked_for(const char *what_) { int n = __argc; for (int i = 1; i < n; i++) if (!strcmp(__argv[i], what_)) return 1; return 0; }
static void alert(const wchar_t *m) { MessageBoxW(NULL, m, L"Bloodcraft", MB_ICONERROR | MB_SETFOREGROUND); }
static int useful(DWORD which) { HANDLE h = GetStdHandle(which); return h && h != INVALID_HANDLE_VALUE && GetFileType(h) != FILE_TYPE_UNKNOWN; }
static int prepare(void) {
  static const wchar_t *const need[] = {L"worlds", L"packs", L"plugins", L"shaders", L"skins", L".build", L".shipped\\.shaders", L".shipped\\.skins"}; W p;
  for (int i = 0; i < 8; i++) { join(p, home, need[i]); make_dirs(p); if (!is_dir(p)) return 0; }
  HANDLE one = CreateMutexW(NULL, FALSE, L"Local\\BloodcraftHandsOver"); if (one) WaitForSingleObject(one, 60000); // two may start at the same moment
  lead(L"sdk"); lead(L"docs"); lead(L"prebuilt"); lead(L"audio"); lead(L"assets");
  hand_over(L"plugins", L".shipped"); hand_over(L"shaders", L".shipped\\.shaders"); hand_over(L"skins", L".shipped\\.skins");
  if (one) { ReleaseMutex(one); CloseHandle(one); }
  return 1;
}
static void console(void) { // for what is asked for from a console, though Windows gave us none
  if (!AttachConsole(ATTACH_PARENT_PROCESS)) return;
  FILE *f; if (!useful(STD_OUTPUT_HANDLE)) freopen_s(&f, "CONOUT$", "w", stdout);
  if (!useful(STD_ERROR_HANDLE)) freopen_s(&f, "CONOUT$", "w", stderr);
  if (!useful(STD_INPUT_HANDLE)) freopen_s(&f, "CONIN$", "r", stdin);
  HANDLE out = CreateFileW(L"CONOUT$", GENERIC_READ | GENERIC_WRITE, 3, NULL, OPEN_EXISTING, 0, NULL), in = CreateFileW(L"CONIN$", GENERIC_READ | GENERIC_WRITE, 3, NULL, OPEN_EXISTING, 0, NULL);
  if (!useful(STD_OUTPUT_HANDLE)) SetStdHandle(STD_OUTPUT_HANDLE, out);
  if (!useful(STD_ERROR_HANDLE)) SetStdHandle(STD_ERROR_HANDLE, out);
  if (!useful(STD_INPUT_HANDLE)) SetStdHandle(STD_INPUT_HANDLE, in);
}
// The end of what it said, as Windows' own text. The first of its last four lines, and on.
static void last_words(const wchar_t *log, wchar_t *o, size_t n) {
  static char b[4001]; DWORD k = 0; HANDLE h = CreateFileW(log, GENERIC_READ, 7, NULL, OPEN_EXISTING, 0, NULL); o[0] = 0; if (h == INVALID_HANDLE_VALUE) return;
  LARGE_INTEGER size; if (GetFileSizeEx(h, &size) && size.QuadPart > 4000) { size.QuadPart -= 4000; SetFilePointerEx(h, size, NULL, FILE_BEGIN); }
  if (!ReadFile(h, b, 4000, &k, NULL)) k = 0;
  CloseHandle(h); while (k && (b[k - 1] == '\n' || b[k - 1] == '\r')) k--; b[k] = 0; char *p = b + k; for (int lines = 0; p > b; p--) if (p[-1] == '\n' && ++lines == 4) break;
  if (!MultiByteToWideChar(CP_UTF8, 0, p, -1, o, (int)n)) o[0] = 0;
}
// Whoever plays a script sits nowhere near a message, and would never see it end.
static void second_copy(void) {
  W log, me; join(log, home, L"last-run.txt"); SECURITY_ATTRIBUTES pass = {sizeof pass, NULL, TRUE}; HANDLE out = CreateFileW(log, GENERIC_WRITE, 7, &pass, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL); if (out == INVALID_HANDLE_VALUE) return;
  STARTUPINFOW s = {.cb = sizeof s, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = out, .hStdError = out}; PROCESS_INFORMATION p; DWORD code = 1; GetModuleFileNameW(NULL, me, 2048);
  wchar_t *line = _wcsdup(GetCommandLineW()); _wputenv_s(L"BLOODCRAFT_SECOND", L"1"); int ok = CreateProcessW(me, line, NULL, NULL, TRUE, 0, NULL, NULL, &s, &p); _wputenv_s(L"BLOODCRAFT_SECOND", L""); free(line); CloseHandle(out);
  if (!ok) return; // then this copy is the game
  AllowSetForegroundWindow(p.dwProcessId); WaitForSingleObject(p.hProcess, INFINITE); GetExitCodeProcess(p.hProcess, &code);
  if (code && !asked_for("--script")) { static wchar_t said[4100], m[8300]; last_words(log, said, 4100); swprintf(m, 8300, L"Bloodcraft stopped unexpectedly.\n\n%ls\n\nThe full message is in %ls.", said, log); alert(m); }
  ExitProcess(code);
}
__attribute__((constructor)) static void start(void) {
  W t, p; if (!GetModuleFileNameW(NULL, here, 2048)) return; *wcsrchr(here, '\\') = 0;
  if (given(L"BLOODCRAFT_SECOND", t)) { _wputenv_s(L"BLOODCRAFT_SECOND", L""); return; }
  W own = L""; if (given(L"LOCALAPPDATA", t)) { join(own, t, L"Bloodcraft"); make_dirs(own); }
  if (own[0] && !given(L"BLOODCRAFT_SOCKET", t)) { join(p, own, L"game.sock"); set(L"BLOODCRAFT_SOCKET", p); }
  join(p, here, L"prebuilt"); int packed = is_dir(p); // else it is being worked on, and runs in its own checkout
  if (packed) {
    if (given(L"BLOODCRAFT_HOME", t)) { if (!GetFullPathNameW(t, 2048, home, NULL)) return; } else wcscpy_s(home, 2048, own);
    join(p, here, L"bcraft.exe"); set(L"BLOODCRAFT_CLI", p); set(L"BLOODCRAFT_HOME", home);
  }
  int talks = asked_for("--server") || asked_for("--help") || asked_for("-h") || asked_for("--nettest") || asked_for("--bench") || asked_for("--shot");
  int heard = useful(STD_ERROR_HANDLE); if (!heard && talks) { console(); heard = 1; }
  if (packed && !asked_for("--help") && !prepare()) { swprintf(p, 2048, L"Bloodcraft can't write to %.1900ls.", home); if (heard) fprintf(stderr, "%ls\n", p); else alert(p); ExitProcess(1); }
  if (packed && !heard) second_copy();
}
#else
typedef int start_win_is_for_windows;
#endif
