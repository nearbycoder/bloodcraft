// What port_win.h promises. Empty on every other system.
#ifdef _WIN32
#include "port_win.h"
#include <aclapi.h>
#include <iphlpapi.h>
#include <psapi.h>
#include <sddl.h>
#include <shellapi.h>
#undef open
#undef read
#undef write
#undef close
#undef unlink
#undef rename
#undef access
#undef getaddrinfo
#undef socket
#undef accept
#undef bind
#undef listen
#undef connect
#undef shutdown
#undef getsockname
#undef getpeername
#undef setsockopt
#undef send
#undef sendto
#undef recv
#undef recvfrom
#undef poll
#undef pollfd
#undef fcntl
#undef stat

// ---- text and paths ----
wchar_t *port_wide(const char *p, wchar_t *o, size_t n) {
  static const wchar_t deep[] = L"\\\\?\\"; wchar_t t[4096]; o[0] = 0;
  if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, p, -1, t, 4096)) return NULL;
  for (wchar_t *c = t; *c; c++) if (*c == '/') *c = '\\';
  // Beyond 259 letters only the whole path will do, with a mark in front that says it is one.
  wchar_t whole[4096]; DWORD k = GetFullPathNameW(t, 4096, whole, NULL); if (!k || k >= 4096) return NULL;
  int mark = k >= 240 && wcsncmp(whole, L"\\\\", 2); if (k + 5 > n) return NULL;
  swprintf(o, n, L"%ls%ls", mark ? deep : L"", whole); return o;
}
char *port_narrow(const wchar_t *w, char *o, size_t n) {
  if (!WideCharToMultiByte(CP_UTF8, 0, w, -1, o, (int)n, NULL, NULL)) { o[0] = 0; return NULL; }
  for (char *c = o; *c; c++) if (*c == '\\') *c = '/';
  return o;
}
static int fault(DWORD e) {
  switch (e) {
  case ERROR_FILE_NOT_FOUND: case ERROR_PATH_NOT_FOUND: errno = ENOENT; break;
  case ERROR_FILE_EXISTS: case ERROR_ALREADY_EXISTS: errno = EEXIST; break;
  case ERROR_ACCESS_DENIED: case ERROR_SHARING_VIOLATION: errno = EACCES; break;
  case ERROR_DISK_FULL: case ERROR_HANDLE_DISK_FULL: errno = ENOSPC; break;
  case ERROR_WRITE_PROTECT: errno = EROFS; break;
  case WSAEWOULDBLOCK: errno = EAGAIN; break;
  case WSAEINTR: errno = EINTR; break;
  case WSAECONNREFUSED: errno = ECONNREFUSED; break;
  default: errno = EIO;
  }
  return -1;
}

// ---- the table ----
enum { FREE, FILES, SOCKETS, PIPES, FIRST = 3, MOST = 4096 };
static struct { int kind, blocks, wait, said; union { HANDLE h; SOCKET s; }; } tab[MOST];
static SRWLOCK gate = SRWLOCK_INIT;
static int keep_h(int kind, HANDLE h, SOCKET s) {
  AcquireSRWLockExclusive(&gate); int f = FIRST; while (f < MOST && tab[f].kind) f++;
  if (f < MOST) { tab[f].kind = kind; tab[f].blocks = 1; tab[f].wait = tab[f].said = 0; if (kind == SOCKETS) tab[f].s = s; else tab[f].h = h; }
  ReleaseSRWLockExclusive(&gate);
  if (f < MOST) return f;
  if (kind == SOCKETS) closesocket(s); else CloseHandle(h);
  errno = EMFILE; return -1;
}
int port_sockets(void) { int n = 0; AcquireSRWLockShared(&gate); for (int f = FIRST; f < MOST; f++) n += tab[f].kind == SOCKETS; ReleaseSRWLockShared(&gate); return n; }
static SOCKET sock(int f) { return f >= FIRST && f < MOST && tab[f].kind == SOCKETS ? tab[f].s : INVALID_SOCKET; }
static HANDLE file(int f) { return f >= FIRST && f < MOST && (tab[f].kind == FILES || tab[f].kind == PIPES) ? tab[f].h : INVALID_HANDLE_VALUE; }

// ---- time ----
int port_clock(int which, struct timespec *t) {
  static LARGE_INTEGER rate; LARGE_INTEGER q; if (!rate.QuadPart) QueryPerformanceFrequency(&rate);
  if (which == PORT_THREAD_CPU) {
    // Counted in turns of the processor's clock, which runs evenly; how fast it runs is measured against the other one,
    // from the first call on. The time Windows itself keeps for a thread moves in steps of 16 ms.
    static LARGE_INTEGER q0; static ULONG64 c0; static double ns; ULONG64 mine; QueryPerformanceCounter(&q); ULONG64 c = __builtin_ia32_rdtsc();
    if (!q0.QuadPart) { q0 = q; c0 = c; Sleep(2); QueryPerformanceCounter(&q); c = __builtin_ia32_rdtsc(); }
    if (c > c0 && q.QuadPart > q0.QuadPart) ns = (double)(q.QuadPart - q0.QuadPart) / rate.QuadPart * 1e9 / (double)(c - c0);
    if (!QueryThreadCycleTime(GetCurrentThread(), &mine)) mine = 0;
    // The rate is known better with every call, so only what is new is counted with it. The whole must never go back.
    static _Thread_local ULONG64 had; static _Thread_local double v; if (mine > had) { v += (double)(mine - had) * ns; had = mine; }
    t->tv_sec = (time_t)(v / 1e9); t->tv_nsec = (long)(v - (double)t->tv_sec * 1e9); return 0;
  }
  QueryPerformanceCounter(&q); t->tv_sec = q.QuadPart / rate.QuadPart; t->tv_nsec = (long)((q.QuadPart % rate.QuadPart) * 1000000000ll / rate.QuadPart); return 0;
}
int port_sleep(const struct timespec *t) {
  static _Thread_local HANDLE timer; LARGE_INTEGER d; d.QuadPart = -(t->tv_sec * 10000000ll + t->tv_nsec / 100);
  if (!timer) { timer = CreateWaitableTimerExW(NULL, NULL, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS); if (!timer) timer = CreateWaitableTimerExW(NULL, NULL, 0, TIMER_ALL_ACCESS); }
  if (timer && SetWaitableTimer(timer, &d, 0, NULL, NULL, FALSE)) WaitForSingleObject(timer, INFINITE); else Sleep((DWORD)(t->tv_sec * 1000 + t->tv_nsec / 1000000));
  return 0;
}

// ---- only this user ----
static TOKEN_USER *whose(HANDLE process) {
  HANDLE k; DWORD n = 0; if (!OpenProcessToken(process, TOKEN_QUERY, &k)) return NULL;
  GetTokenInformation(k, TokenUser, NULL, 0, &n); TOKEN_USER *u = malloc(n + 1); if (u && !GetTokenInformation(k, TokenUser, u, n, &n)) { free(u); u = NULL; } CloseHandle(k); return u;
}
static int us(HANDLE process) { TOKEN_USER *a = whose(process), *b = whose(GetCurrentProcess()); int same = a && b && EqualSid(a->User.Sid, b->User.Sid); free(a); free(b); return same; }
// For a new file or folder: this user and Windows itself, nobody else, whatever the folder around it allows.
static int private_to_us(SECURITY_ATTRIBUTES *a) {
  TOKEN_USER *u = whose(GetCurrentProcess()); wchar_t *sid = NULL, text[400]; a->nLength = sizeof *a; a->bInheritHandle = FALSE; a->lpSecurityDescriptor = NULL;
  if (u && ConvertSidToStringSidW(u->User.Sid, &sid)) { swprintf(text, 400, L"O:%lsD:P(A;OICI;FA;;;%ls)(A;OICI;FA;;;SY)", sid, sid); ConvertStringSecurityDescriptorToSecurityDescriptorW(text, SDDL_REVISION_1, &a->lpSecurityDescriptor, NULL); LocalFree(sid); }
  free(u); return a->lpSecurityDescriptor != NULL;
}
int port_vault(const char *p) {
  wchar_t w[4200]; SECURITY_ATTRIBUTES a; if (!port_wide(p, w, 4200) || !private_to_us(&a)) return 0;
  int ok = CreateDirectoryW(w, &a);
  if (!ok && GetLastError() == ERROR_ALREADY_EXISTS) {
    DWORD at = GetFileAttributesW(w); PACL l; BOOL there, usual; ok = at != INVALID_FILE_ATTRIBUTES && at & FILE_ATTRIBUTE_DIRECTORY && !(at & FILE_ATTRIBUTE_REPARSE_POINT)
      && GetSecurityDescriptorDacl(a.lpSecurityDescriptor, &there, &l, &usual) && there && !SetNamedSecurityInfoW(w, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION | PROTECTED_DACL_SECURITY_INFORMATION, NULL, NULL, l, NULL);
  }
  LocalFree(a.lpSecurityDescriptor); return ok;
}
static int trusted(PSID s) { TOKEN_USER *u = whose(GetCurrentProcess()); int ok = u && (EqualSid(s, u->User.Sid) || IsWellKnownSid(s, WinLocalSystemSid) || IsWellKnownSid(s, WinBuiltinAdministratorsSid)); free(u); return ok; }
static int look(HANDLE h, struct port_stat *s) {
  PACL l = NULL; PSID owner = NULL; PSECURITY_DESCRIPTOR d = NULL; FILE_ATTRIBUTE_TAG_INFO t; LARGE_INTEGER n = {0};
  if (!GetFileInformationByHandleEx(h, FileAttributeTagInfo, &t, sizeof t) || GetSecurityInfo(h, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION | OWNER_SECURITY_INFORMATION, &owner, NULL, &l, NULL, &d)) { errno = EACCES; return -1; }
  int link = t.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT, only = l != NULL; // no list at all means everybody
  for (DWORD i = 0; only && i < l->AceCount; i++) {
    ACE_HEADER *a; if (!GetAce(l, i, (void **)&a)) { only = 0; break; }
    if (a->AceType != ACCESS_DENIED_ACE_TYPE) only = a->AceType == ACCESS_ALLOWED_ACE_TYPE && trusted(&((ACCESS_ALLOWED_ACE *)a)->SidStart);
  }
  s->st_mode = (link ? t.ReparseTag == 0x80000023 /* a local socket */ ? 0140000 : 0120000 : t.FileAttributes & FILE_ATTRIBUTE_DIRECTORY ? 0040000 : 0100000) | (only ? 0600 : 0644);
  s->st_uid = owner && trusted(owner) ? getuid() : 0; if (GetFileSizeEx(h, &n)) s->st_size = n.QuadPart; else s->st_size = 0;
  FILETIME w; s->st_changed = GetFileTime(h, NULL, NULL, &w) ? (int64_t)(((uint64_t)w.dwHighDateTime << 32 | w.dwLowDateTime) / 10000000) - 11644473600 : 0;
  LocalFree(d); return 0;
}
int port_lstat(const char *p, struct port_stat *s) {
  wchar_t w[4200]; if (!port_wide(p, w, 4200)) { errno = ENOENT; return -1; }
  HANDLE h = CreateFileW(w, READ_CONTROL | FILE_READ_ATTRIBUTES, 7, NULL, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, NULL); if (h == INVALID_HANDLE_VALUE) return fault(GetLastError());
  int r = look(h, s); CloseHandle(h); return r;
}
int port_stat(const char *p, struct port_stat *s) {
  wchar_t w[4200]; if (!port_wide(p, w, 4200)) { errno = ENOENT; return -1; }
  HANDLE h = CreateFileW(w, READ_CONTROL | FILE_READ_ATTRIBUTES, 7, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
  if (h == INVALID_HANDLE_VALUE) { DWORD e = GetLastError(); return e == ERROR_CANT_ACCESS_FILE ? port_lstat(p, s) : fault(e); } // the Store's programs are links that only starting them follows
  int r = look(h, s); CloseHandle(h); return r;
}
int port_fstat(int f, struct port_stat *s) { HANDLE h = file(f); if (h == INVALID_HANDLE_VALUE) { errno = EBADF; return -1; } return look(h, s); }
int port_hidden(const char *p) { struct port_stat s; return !port_lstat(p, &s) && S_ISREG(s.st_mode) && !(s.st_mode & 077); }

// ---- files ----
int port_open(const char *p, int how, ...) {
  wchar_t w[4200]; int mode = 0; if (how & O_CREAT) { va_list v; va_start(v, how); mode = va_arg(v, int); va_end(v); }
  if (!port_wide(p, w, 4200)) { errno = ENOENT; return -1; }
  int kind = how & (O_WRONLY | O_RDWR); SECURITY_ATTRIBUTES a, *own = NULL; if (how & O_CREAT && !(mode & 077)) { if (!private_to_us(&a)) { errno = EACCES; return -1; } own = &a; }
  DWORD make = how & O_CREAT ? how & O_EXCL ? CREATE_NEW : how & O_TRUNC ? CREATE_ALWAYS : OPEN_ALWAYS : how & O_TRUNC ? TRUNCATE_EXISTING : OPEN_EXISTING;
  HANDLE h = INVALID_HANDLE_VALUE;
  // Programs that look at every new file, against viruses or for searching, may hold it for a moment.
  for (int i = 0; i < 10; i++) {
    h = CreateFileW(w, how & O_APPEND ? FILE_APPEND_DATA | READ_CONTROL | SYNCHRONIZE : kind == O_WRONLY ? GENERIC_WRITE : kind == O_RDWR ? GENERIC_READ | GENERIC_WRITE : GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, own, make, FILE_ATTRIBUTE_NORMAL | (how & O_NOFOLLOW ? FILE_FLAG_OPEN_REPARSE_POINT : 0), NULL);
    if (h != INVALID_HANDLE_VALUE || GetLastError() != ERROR_SHARING_VIOLATION) break;
    Sleep(5);
  }
  DWORD e = GetLastError(); if (own) LocalFree(a.lpSecurityDescriptor);
  if (h == INVALID_HANDLE_VALUE) return fault(e);
  FILE_ATTRIBUTE_TAG_INFO t; if (how & O_NOFOLLOW && (!GetFileInformationByHandleEx(h, FileAttributeTagInfo, &t, sizeof t) || t.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)) { CloseHandle(h); errno = ELOOP; return -1; }
  return keep_h(FILES, h, 0);
}
int port_hide(const char *p, const void *b, size_t n) {
  char q[4110]; snprintf(q, sizeof q, "%s.new", p); port_unlink(q); int f = port_open(q, O_WRONLY | O_CREAT | O_EXCL, 0600); if (f < 0) return 0;
  int ok = port_write(f, b, n) == (ssize_t)n && !port_fsync(f); port_close(f); if (!ok || port_rename(q, p)) { port_unlink(q); return 0; } return 1;
}
int port_fsync(int f) { HANDLE h = file(f); return h != INVALID_HANDLE_VALUE && FlushFileBuffers(h) ? 0 : fault(GetLastError()); }
int port_unlink(const char *p) { wchar_t w[4200]; if (!port_wide(p, w, 4200)) return -1; return DeleteFileW(w) ? 0 : fault(GetLastError()); }
int port_rename(const char *a, const char *b) {
  wchar_t v[4200], w[4200]; DWORD e = 0; if (!port_wide(a, v, 4200) || !port_wide(b, w, 4200)) return -1;
  for (int i = 0; i < 25; i++) { if (MoveFileExW(v, w, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) return 0; e = GetLastError(); if (e != ERROR_ACCESS_DENIED && e != ERROR_SHARING_VIOLATION) break; Sleep(8); }
  return fault(e);
}
int port_access(const char *p, int how) { wchar_t w[4200]; (void)how; DWORD a = port_wide(p, w, 4200) ? GetFileAttributesW(w) : INVALID_FILE_ATTRIBUTES; if (a == INVALID_FILE_ATTRIBUTES || a & FILE_ATTRIBUTE_DIRECTORY) { errno = ENOENT; return -1; } return 0; }
ssize_t port_pread(int f, void *b, size_t n, uint64_t at) {
  HANDLE h = file(f); DWORD k = 0; OVERLAPPED o = {0}; o.Offset = (DWORD)at; o.OffsetHigh = (DWORD)(at >> 32); if (h == INVALID_HANDLE_VALUE) { errno = EBADF; return -1; }
  return ReadFile(h, b, n > 1 << 30 ? 1 << 30 : (DWORD)n, &k, &o) ? (ssize_t)k : GetLastError() == ERROR_HANDLE_EOF ? 0 : fault(GetLastError());
}
ssize_t port_write(int f, const void *b, size_t n) {
  if (sock(f) != INVALID_SOCKET) return port_sendto(f, b, n, 0, NULL, 0);
  HANDLE h = file(f); DWORD k = 0; if (h == INVALID_HANDLE_VALUE) { errno = EBADF; return -1; } return WriteFile(h, b, n > 1 << 30 ? 1 << 30 : (DWORD)n, &k, NULL) ? (ssize_t)k : fault(GetLastError());
}

// ---- what is typed at a console ----
// Windows has no way to ask whether a line is ready that works for a console and a pipe alike, so a thread waits for it.
static SRWLOCK said = SRWLOCK_INIT; static char typed[8192]; static size_t typed_n; static int typed_over, typing;
static unsigned __stdcall listener(void *x) {
  (void)x; HANDLE in = GetStdHandle(STD_INPUT_HANDLE); char b[1024]; DWORD k;
  for (;;) {
    int ok = in && in != INVALID_HANDLE_VALUE && ReadFile(in, b, sizeof b, &k, NULL) && k; AcquireSRWLockExclusive(&said);
    if (!ok) typed_over = 1; else { if (typed_n + k <= sizeof typed) { memcpy(typed + typed_n, b, k); typed_n += k; } }
    ReleaseSRWLockExclusive(&said); if (!ok) return 0;
  }
}
static ssize_t typed_take(void *b, size_t n) {
  AcquireSRWLockExclusive(&said); size_t k = typed_n < n ? typed_n : n; memcpy(b, typed, k); memmove(typed, typed + k, typed_n - k); typed_n -= k; ReleaseSRWLockExclusive(&said); return (ssize_t)k;
}

ssize_t port_read(int f, void *b, size_t n) {
  if (f == 0) return typed_take(b, n);
  if (sock(f) != INVALID_SOCKET) return port_recvfrom(f, b, n, 0, NULL, NULL);
  HANDLE h = file(f); DWORD k = 0, w = 0; if (h == INVALID_HANDLE_VALUE) { errno = EBADF; return -1; } if (n > 1 << 30) n = 1 << 30;
  if (tab[f].kind == PIPES) { if (!PeekNamedPipe(h, NULL, 0, NULL, &w, NULL)) return 0; if (!w) { errno = EAGAIN; return -1; } if (n > w) n = w; }
  return ReadFile(h, b, (DWORD)n, &k, NULL) ? (ssize_t)k : GetLastError() == ERROR_BROKEN_PIPE ? 0 : fault(GetLastError());
}
// Closing while something has come and wasn't read makes Windows cut the line, and the other side loses even what had
// reached it: a guest who is turned away would never hear why. So whoever has said its last word reads on until the other
// side is done too, for a second at most.
static volatile LONG lingering;
static unsigned __stdcall linger(void *x) {
  SOCKET s = (SOCKET)x; ULONGLONG end = GetTickCount64() + 1000; char b[4096]; int r = 1;
  while (r) { ULONGLONG now = GetTickCount64(); if (now >= end) break; WSAPOLLFD p = {.fd = s, .events = POLLRDNORM}; if (WSAPoll(&p, 1, (int)(end - now)) <= 0) break; r = recv(s, b, sizeof b, 0); if (r < 0) break; }
  closesocket(s); InterlockedDecrement(&lingering); return 0;
}
static void last_ones(void) { for (int i = 0; i < 50 && lingering; i++) Sleep(20); }
static int lingers(SOCKET s) {
  static LONG once; if (!InterlockedExchange(&once, 1)) atexit(last_ones);
  if (InterlockedIncrement(&lingering) > 64) { InterlockedDecrement(&lingering); return 0; } // a flood of them isn't worth it
  HANDLE t = (HANDLE)_beginthreadex(NULL, 65536, linger, (void *)s, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL); if (!t) { InterlockedDecrement(&lingering); return 0; }
  CloseHandle(t); return 1;
}

int port_close(int f) {
  if (f < FIRST || f >= MOST) return -1;
  AcquireSRWLockExclusive(&gate); int kind = tab[f].kind, said = tab[f].said; HANDLE h = tab[f].h; SOCKET s = tab[f].s; tab[f].kind = FREE; ReleaseSRWLockExclusive(&gate);
  if (kind == SOCKETS && said && lingers(s)) return 0;
  if (kind == SOCKETS) return closesocket(s) ? fault((DWORD)WSAGetLastError()) : 0;
  return kind && CloseHandle(h) ? 0 : -1;
}

// ---- sockets ----
static INIT_ONCE sockets_once = INIT_ONCE_STATIC_INIT;
static BOOL CALLBACK sockets_begin(PINIT_ONCE o, void *x, void **y) { WSADATA d; (void)o; (void)x; (void)y; WSAStartup(MAKEWORD(2, 2), &d); return TRUE; }
static int bad(void) { return fault((DWORD)WSAGetLastError()); }
static void blocking(int f, int on) { u_long no = !on; if (!ioctlsocket(tab[f].s, FIONBIO, &no)) tab[f].blocks = on; }
static void sockets(void) { InitOnceExecuteOnce(&sockets_once, sockets_begin, NULL, NULL); }
int port_getaddrinfo(const char *host, const char *port, const struct addrinfo *want, struct addrinfo **out) { sockets(); return getaddrinfo(host, port, want, out); }
int port_socket(int d, int t, int p) {
  sockets(); int how = t; t &= ~(SOCK_CLOEXEC | SOCK_NONBLOCK);
  SOCKET s = WSASocketW(d, t, p, NULL, 0, WSA_FLAG_OVERLAPPED | WSA_FLAG_NO_HANDLE_INHERIT); if (s == INVALID_SOCKET) return bad();
  // Else a call that nobody heard makes the next one that did come look like an error.
  if (t == SOCK_DGRAM) { BOOL no = FALSE; DWORD k; WSAIoctl(s, _WSAIOW(IOC_VENDOR, 12), &no, sizeof no, NULL, 0, &k, NULL, NULL); }
  int f = keep_h(SOCKETS, NULL, s); if (f >= 0 && how & SOCK_NONBLOCK) blocking(f, 0); return f;
}
int port_accept4(int l, struct sockaddr *a, socklen_t *n, int how) {
  SOCKET s = accept(sock(l), a, n); if (s == INVALID_SOCKET) return bad();
  SetHandleInformation((HANDLE)s, HANDLE_FLAG_INHERIT, 0); int f = keep_h(SOCKETS, NULL, s); if (f >= 0) blocking(f, !(how & SOCK_NONBLOCK)); return f;
}
int port_bind(int f, const struct sockaddr *a, socklen_t n) { return bind(sock(f), a, n) ? bad() : 0; }
int port_listen(int f, int many) { return listen(sock(f), many) ? bad() : 0; }
int port_connect(int f, const struct sockaddr *a, socklen_t n) {
  if (!tab[f].wait || !tab[f].blocks) return connect(sock(f), a, n) ? bad() : 0;
  // Waits no longer than it was told to with SO_SNDTIMEO, which Windows itself doesn't heed here.
  blocking(f, 0); int r = connect(sock(f), a, n), e = r ? WSAGetLastError() : 0;
  if (e == WSAEWOULDBLOCK) {
    fd_set ok, no; FD_ZERO(&ok); FD_ZERO(&no); FD_SET(sock(f), &ok); FD_SET(sock(f), &no); struct timeval t = {tab[f].wait / 1000, tab[f].wait % 1000 * 1000}; int l = sizeof e;
    if (select(0, NULL, &ok, &no, &t) <= 0) e = WSAETIMEDOUT; else if (getsockopt(sock(f), SOL_SOCKET, SO_ERROR, (char *)&e, &l)) e = WSAGetLastError();
  }
  blocking(f, 1); return e ? fault((DWORD)e) : 0;
}
int port_shutdown(int f, int how) { if (shutdown(sock(f), how)) return bad(); if (how != SD_RECEIVE) tab[f].said = 1; return 0; }
int port_getsockname(int f, struct sockaddr *a, socklen_t *n) { return getsockname(sock(f), a, n) ? bad() : 0; }
int port_getpeername(int f, struct sockaddr *a, socklen_t *n) { return getpeername(sock(f), a, n) ? bad() : 0; }
int port_setsockopt(int f, int level, int what, const void *v, socklen_t n) {
  if (level == SOL_SOCKET && what == SO_SNDTIMEO) { const struct timeval *t = v; tab[f].wait = t->tv_sec * 1000 + t->tv_usec / 1000; return 0; }
  if (level == SOL_SOCKET && what == SO_RCVTIMEO) { const struct timeval *t = v; DWORD ms = (DWORD)(t->tv_sec * 1000 + t->tv_usec / 1000); return setsockopt(sock(f), level, what, (char *)&ms, sizeof ms) ? bad() : 0; }
  if (level == SOL_SOCKET && what == SO_REUSEPORT) return 0;
  if (level == IPPROTO_TCP && what == TCP_NOTSENT_LOWAT) { int room = 131072; return setsockopt(sock(f), SOL_SOCKET, SO_SNDBUF, (char *)&room, sizeof room) ? bad() : 0; }
  // For a door it would let another program take the port over, and a port just left is free without it.
  if (level == SOL_SOCKET && what == SO_REUSEADDR) { int t = 0, l = sizeof t; if (!getsockopt(sock(f), SOL_SOCKET, SO_TYPE, (char *)&t, &l) && t == SOCK_STREAM) return 0; }
  return setsockopt(sock(f), level, what, v, n) ? bad() : 0;
}
ssize_t port_sendto(int f, const void *b, size_t n, int how, const struct sockaddr *a, socklen_t an) {
  (void)how; SOCKET s = sock(f); if (s == INVALID_SOCKET) { errno = EBADF; return -1; }
  if (a) { int r = sendto(s, b, (int)n, 0, a, an); return r < 0 ? bad() : r; }
  // Windows takes one piece of any size while it has any room at all, so it gets small ones.
  size_t g = 0; while (g < n) { int r = send(s, (const char *)b + g, n - g > 32768 ? 32768 : (int)(n - g), 0); if (r < 0) return g ? (ssize_t)g : bad(); g += (size_t)r; if (!r) break; }
  return (ssize_t)g;
}
ssize_t port_recvfrom(int f, void *b, size_t n, int how, struct sockaddr *a, socklen_t *an) {
  (void)how; int r = recvfrom(sock(f), b, n > 1 << 30 ? 1 << 30 : (int)n, 0, a, an); return r < 0 ? bad() : r;
}
int port_fcntl(int f, int what, ...) { int v = 0; if (what == F_SETFL) { va_list a; va_start(a, what); v = va_arg(a, int); va_end(a); } if (sock(f) == INVALID_SOCKET) return 0; if (what == F_GETFL) return tab[f].blocks ? 0 : O_NONBLOCK; if (what == F_SETFL) blocking(f, !(v & O_NONBLOCK)); return 0; }
int port_poll(struct port_pollfd *p, int n, int ms) {
  if (n == 1 && p->fd == 0) {
    if (!typing) { typing = 1; HANDLE t = (HANDLE)_beginthreadex(NULL, 65536, listener, NULL, 0, NULL); if (t) CloseHandle(t); }
    AcquireSRWLockExclusive(&said); p->revents = typed_n ? POLLIN : typed_over ? POLLERR : 0; ReleaseSRWLockExclusive(&said); return p->revents != 0;
  }
  WSAPOLLFD q[16]; if (n > 16) return -1; for (int i = 0; i < n; i++) q[i] = (WSAPOLLFD){sock(p[i].fd), p[i].events, 0};
  int r = WSAPoll(q, (ULONG)n, ms); for (int i = 0; i < n; i++) p[i].revents = r > 0 ? q[i].revents : 0; return r < 0 ? bad() : r;
}
int port_peer(int f, pid_t *pid, uid_t *uid) {
  ULONG p = 0; DWORD k = 0; if (WSAIoctl(sock(f), _WSAIOR(IOC_VENDOR, 256), NULL, 0, &p, sizeof p, &k, NULL, NULL)) return -1; // SIO_AF_UNIX_GETPEERPID
  HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, p); *pid = (int)p; *uid = h && us(h) ? getuid() : 0; if (h) CloseHandle(h); return 0;
}

uint32_t port_rtt(int f) {
  // SIO_TCP_INFO and the start of its answer, which older headers don't have.
  struct { DWORD state, piece; uint64_t ms; DWORD stamps, rtt; char more[128]; } i = {0}; DWORD v = 0, k = 0;
  return WSAIoctl(sock(f), _WSAIORW(IOC_VENDOR, 39), &v, sizeof v, &i, sizeof i, &k, NULL, NULL) ? 0 : i.rtt;
}

int getifaddrs(struct ifaddrs **o) {
  ULONG n = 32768; IP_ADAPTER_ADDRESSES *all = NULL; ULONG r; *o = NULL;
  do { free(all); all = malloc(n); r = all ? GetAdaptersAddresses(AF_UNSPEC, GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER | GAA_FLAG_INCLUDE_GATEWAYS, NULL, all, &n) : 1; } while (r == ERROR_BUFFER_OVERFLOW);
  if (r) { free(all); return -1; }
  size_t many = 0; for (IP_ADAPTER_ADDRESSES *a = all; a; a = a->Next) for (IP_ADAPTER_UNICAST_ADDRESS *u = a->FirstUnicastAddress; u; u = u->Next) many++;
  struct ifaddrs *l = calloc(many + 1, sizeof *l); size_t k = 0; if (!l) { free(all); return -1; }
  for (IP_ADAPTER_ADDRESSES *a = all; a; a = a->Next) for (IP_ADAPTER_UNICAST_ADDRESS *u = a->FirstUnicastAddress; u; u = u->Next) {
    struct ifaddrs *i = l + k; memcpy(&i->at, u->Address.lpSockaddr, (size_t)u->Address.iSockaddrLength); i->ifa_addr = (void *)&i->at; port_narrow(a->FriendlyName, i->ifa_name, sizeof i->ifa_name);
    int line = a->IfType == IF_TYPE_PPP || a->IfType == IF_TYPE_TUNNEL || a->IfType == IF_TYPE_PROP_VIRTUAL;
    i->ifa_flags = (a->OperStatus == IfOperStatusUp ? IFF_RUNNING : 0) | (a->IfType == IF_TYPE_SOFTWARE_LOOPBACK ? IFF_LOOPBACK : 0) | (line ? IFF_POINTOPOINT : IFF_BROADCAST);
    // The inner networks of WSL and Hyper-V, where no friend is. One that leads out is the computer's own.
    if (!strncmp(i->ifa_name, "vEthernet", 9) && !a->FirstGatewayAddress) continue;
    if (i->at.ss_family == AF_INET) {
      struct sockaddr_in *b = (void *)&i->all; *b = *(struct sockaddr_in *)&i->at; ULONG mask = u->OnLinkPrefixLength ? htonl(~0u << (32 - (u->OnLinkPrefixLength > 32 ? 32 : u->OnLinkPrefixLength))) : 0;
      b->sin_addr.s_addr |= ~mask; i->ifa_broadaddr = (void *)b;
    }
    if (k) l[k - 1].ifa_next = i;
    k++;
  }
  free(all); if (!k) { free(l); l = NULL; } *o = l; return 0;
}

// ---- threads ----
struct begin { void *(*f)(void *); void *x; };
static unsigned __stdcall run(void *v) { struct begin b = *(struct begin *)v; free(v); b.f(b.x); return 0; }
int port_thread_start(pthread_t *t, void *(*f)(void *), void *x) {
  struct begin *b = malloc(sizeof *b); if (!b) return ENOMEM; b->f = f; b->x = x; *t = (HANDLE)_beginthreadex(NULL, 0, run, b, 0, NULL); if (*t) return 0; free(b); return EAGAIN;
}

// ---- this program ----
BOOLEAN NTAPI SystemFunction036(void *b, ULONG n); // RtlGenRandom, as its makers document it
ssize_t port_random(void *b, size_t n) { if (n > 1 << 20) n = 1 << 20; if (SystemFunction036(b, (ULONG)n)) return (ssize_t)n; errno = EIO; return -1; }
ssize_t port_self(char *b, size_t n) { wchar_t w[4096]; char p[8192]; DWORD k = GetModuleFileNameW(NULL, w, 4096); if (!k || k >= 4096 || !port_narrow(w, p, sizeof p)) return -1; size_t l = strlen(p); if (l > n) l = n; memcpy(b, p, l); return (ssize_t)l; }
long port_resident_mb(void) { PROCESS_MEMORY_COUNTERS c = {.cb = sizeof c}; return GetProcessMemoryInfo(GetCurrentProcess(), &c, sizeof c) ? (long)(c.PagefileUsage >> 20) : 0; }
static void (*at_end)(int);
static BOOL WINAPI told(DWORD what) { at_end(SIGTERM); if (what == CTRL_CLOSE_EVENT || what == CTRL_LOGOFF_EVENT || what == CTRL_SHUTDOWN_EVENT) Sleep(20000); return TRUE; }
// There is no signal to end a program that has neither a window nor a console. So one waits for an event with its number:
// [Threading.EventWaitHandle]::OpenExisting("Local\Bloodcraft-ends-1234").Set() in PowerShell ends number 1234 properly.
static unsigned __stdcall ends(void *e) { while (WaitForSingleObject(e, INFINITE) == WAIT_OBJECT_0) at_end(SIGTERM); return 0; }
void port_on_end(void (*f)(int)) {
  int first = !at_end; at_end = f; SetConsoleCtrlHandler(NULL, FALSE); SetConsoleCtrlHandler(told, TRUE); if (!first) return;
  wchar_t n[64]; swprintf(n, 64, L"Local\\Bloodcraft-ends-%lu", GetCurrentProcessId()); HANDLE e = CreateEventW(NULL, FALSE, FALSE, n), t = e ? (HANDLE)_beginthreadex(NULL, 65536, ends, e, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL) : NULL; if (t) CloseHandle(t);
}

// ---- other programs ----
static struct { HANDLE h, job; DWORD pid; } child[64];
typedef struct { wchar_t *b; size_t n, cap; } Text;
static void put(Text *t, const wchar_t *s, size_t k) { if (t->n + k + 1 > t->cap) { t->cap = (t->n + k + 1) * 2; t->b = realloc(t->b, t->cap * 2); } memcpy(t->b + t->n, s, k * 2); t->n += k; t->b[t->n] = 0; }
static wchar_t *widen(const char *s) { int k = MultiByteToWideChar(CP_UTF8, 0, s, -1, NULL, 0); wchar_t *w = malloc((size_t)(k + 1) * 2); if (!MultiByteToWideChar(CP_UTF8, 0, s, -1, w, k)) w[0] = 0; return w; }
// One argument, so that the program reads back exactly this: quotes around it, and a backslash doubled where a quote follows.
static void quote(Text *t, const char *s) {
  wchar_t *w = widen(s); if (t->n) put(t, L" ", 1);
  if (*w && !wcspbrk(w, L" \t\n\v\"")) { put(t, w, wcslen(w)); free(w); return; }
  put(t, L"\"", 1);
  for (wchar_t *c = w;; c++) {
    size_t k = 0; while (*c == '\\') { c++; k++; }
    if (!*c) k *= 2; else if (*c == '"') k = k * 2 + 1;
    while (k--) put(t, L"\\", 1);
    if (!*c) break;
    put(t, c, 1);
  }
  put(t, L"\"", 1); free(w);
}
int port_find(const char *name, const char *ending, char *o, size_t n) {
  wchar_t w[4096], *path = NULL, *name_w = widen(name), *end_w = widen(ending); DWORD k = GetEnvironmentVariableW(L"PATH", NULL, 0); int ok = 0;
  if (k) { path = malloc((size_t)k * 2); GetEnvironmentVariableW(L"PATH", path, k); }
  // Not beside us and not in the folder we stand in, where Windows would look first.
  if (path) { DWORD r = SearchPathW(path, name_w, end_w, 4096, w, NULL); ok = r && r < 4096 && port_narrow(w, o, n); }
  free(path); free(name_w); free(end_w); return ok;
}
static int same_name(const wchar_t *a, const wchar_t *b) { while (*a && *a != '=' && towupper(*a) == towupper(*b)) { a++; b++; } return *a == '=' && (*b == '=' || !*b); }
int port_start(const char *prog, char *const *v, char *const *env, int add, const char *dir, const char *in, const char *log, int *out, int gently) {
  int c = 1; while (c < 64 && child[c].h) c++;
  size_t pn = strlen(prog); wchar_t exe[4200], where[4200]; if (c == 64 || pn < 5 || _stricmp(prog + pn - 4, ".exe") || !port_wide(prog, exe, 4200) || !port_wide(dir, where, 4200)) return 0;
  Text line = {0}, block = {0}; for (int i = 0; v[i]; i++) quote(&line, v[i]);
  wchar_t *mine[64]; int m = 0; for (; env && env[m] && m < 63; m++) mine[m] = widen(env[m]); mine[m] = NULL;
  wchar_t *ours = add ? GetEnvironmentStringsW() : NULL;
  for (wchar_t *e = ours; e && *e; e += wcslen(e) + 1) { int again = 0; for (int i = 0; i < m; i++) again |= same_name(e, mine[i]); if (!again) put(&block, e, wcslen(e) + 1); }
  for (int i = 0; i < m; i++) { if (wcschr(mine[i], '=') > mine[i]) put(&block, mine[i], wcslen(mine[i]) + 1); free(mine[i]); }
  put(&block, L"\0", 2); if (ours) FreeEnvironmentStringsW(ours);
  SECURITY_ATTRIBUTES pass = {sizeof pass, NULL, TRUE}; HANDLE io[2] = {INVALID_HANDLE_VALUE, INVALID_HANDLE_VALUE}, far_end = NULL; wchar_t lw[4200];
  if (!in || port_wide(in, lw, 4200)) io[0] = CreateFileW(in ? lw : L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &pass, OPEN_EXISTING, 0, NULL);
  if (log) { if (port_wide(log, lw, 4200)) io[1] = CreateFileW(lw, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, &pass, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL); }
  else if (CreatePipe(&far_end, &io[1], &pass, 1 << 20)) SetHandleInformation(far_end, HANDLE_FLAG_INHERIT, 0);
  // Only these two go along; whatever else is open here stays here.
  SIZE_T room = 0; InitializeProcThreadAttributeList(NULL, 1, 0, &room); LPPROC_THREAD_ATTRIBUTE_LIST list = malloc(room); STARTUPINFOEXW s = {0}; PROCESS_INFORMATION p = {0}; int ok = 0; HANDLE job = NULL;
  if (io[0] != INVALID_HANDLE_VALUE && io[1] != INVALID_HANDLE_VALUE && list && InitializeProcThreadAttributeList(list, 1, 0, &room)) {
    UpdateProcThreadAttribute(list, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, io, sizeof io, NULL, NULL);
    s.StartupInfo.cb = sizeof s; s.StartupInfo.dwFlags = STARTF_USESTDHANDLES; s.StartupInfo.hStdInput = io[0]; s.StartupInfo.hStdOutput = s.StartupInfo.hStdError = io[1]; s.lpAttributeList = list;
    job = CreateJobObjectW(NULL, NULL); JOBOBJECT_EXTENDED_LIMIT_INFORMATION l = {0}; l.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION;
    ok = job && SetInformationJobObject(job, JobObjectExtendedLimitInformation, &l, sizeof l)
      && CreateProcessW(exe, line.b, NULL, NULL, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED | CREATE_UNICODE_ENVIRONMENT | EXTENDED_STARTUPINFO_PRESENT | (gently ? BELOW_NORMAL_PRIORITY_CLASS : 0), block.b, where, &s.StartupInfo, &p);
    // It must not take a step before it is in the job, or what it starts first would get away.
    if (ok && !AssignProcessToJobObject(job, p.hProcess)) { TerminateProcess(p.hProcess, 126); CloseHandle(p.hProcess); CloseHandle(p.hThread); ok = 0; }
    if (ok) { ResumeThread(p.hThread); CloseHandle(p.hThread); }
    DeleteProcThreadAttributeList(list);
  }
  free(list); free(line.b); free(block.b); for (int i = 0; i < 2; i++) if (io[i] != INVALID_HANDLE_VALUE) CloseHandle(io[i]);
  if (!ok) { if (job) CloseHandle(job); if (far_end) CloseHandle(far_end); return 0; }
  if (far_end) *out = keep_h(PIPES, far_end, 0);
  child[c].h = p.hProcess; child[c].job = job; child[c].pid = p.dwProcessId; return c;
}
int port_child_pid(int c) { return c > 0 && c < 64 && child[c].h ? (int)child[c].pid : 0; }
int port_over(int c, int *code) {
  DWORD r = 255; if (c <= 0 || c >= 64 || !child[c].h) { *code = 255; return 1; }
  if (WaitForSingleObject(child[c].h, 0) != WAIT_OBJECT_0) return 0;
  GetExitCodeProcess(child[c].h, &r); *code = r > 255 ? 254 : (int)r; CloseHandle(child[c].h); CloseHandle(child[c].job); child[c].h = child[c].job = NULL; return 1;
}
void port_hold(int c, size_t mb, int seconds) {
  if (c <= 0 || c >= 64 || !child[c].h) return; JOBOBJECT_EXTENDED_LIMIT_INFORMATION l = {0}; l.BasicLimitInformation.PerJobUserTimeLimit.QuadPart = seconds * 10000000ll; l.JobMemoryLimit = mb << 20;
  l.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION | JOB_OBJECT_LIMIT_JOB_TIME | JOB_OBJECT_LIMIT_JOB_MEMORY; SetInformationJobObject(child[c].job, JobObjectExtendedLimitInformation, &l, sizeof l);
}
void port_end(int c) { if (c > 0 && c < 64 && child[c].h) TerminateJobObject(child[c].job, 254); }
#else
typedef int port_win_is_for_windows;
#endif
