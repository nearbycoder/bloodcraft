// How `bcraft` reaches the game on Windows, where Blood's own library has no local sockets. Elsewhere nothing here runs.
#include <stddef.h>
#include <stdint.h>
#ifdef _WIN32
#define _CRT_SECURE_NO_WARNINGS
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static SOCKET line[8]; static int begun;
// Says `b` to the game that listens at `p`. A number to listen with, or -1 when nobody is there.
int32_t bk_call(const uint8_t *p, size_t pn, const uint8_t *b, size_t n) {
  struct { unsigned short family; char path[108]; } a = {AF_UNIX, ""}; WSADATA d; if (pn >= sizeof a.path) return -1;
  memcpy(a.path, p, pn); if (!begun) begun = !WSAStartup(MAKEWORD(2, 2), &d);
  int k = 0; while (k < 8 && line[k]) k++; if (k == 8) return -1;
  SOCKET s = socket(AF_UNIX, SOCK_STREAM, 0); if (s == INVALID_SOCKET) return -1;
  int ok = !connect(s, (struct sockaddr *)&a, sizeof a);
  while (ok && n) { int r = send(s, (const char *)b, n > 65536 ? 65536 : (int)n, 0); if (r <= 0) ok = 0; else { b += r; n -= (size_t)r; } }
  if (!ok || shutdown(s, SD_SEND)) { closesocket(s); return -1; }
  line[k] = s; return k;
}
// What comes back, waiting for it. 0 at the end.
int32_t bk_hear(int32_t k, uint8_t *b, size_t n) { int r = recv(line[k], (char *)b, n > 1 << 30 ? 1 << 30 : (int)n, 0); return r > 0 ? r : 0; }
void bk_over(int32_t k) { closesocket(line[k]); line[k] = 0; }

static void set(const wchar_t *name, const wchar_t *a, const wchar_t *b) {
  wchar_t t[4096]; if (GetEnvironmentVariableW(name, t, 4096)) return;
  swprintf(t, 4096, L"%ls%ls", a, b); for (wchar_t *c = t; *c; c++) if (*c == '\\') *c = '/'; _wputenv_s(name, t);
}
// The same places that game/native/start_win.c gives the game.
__attribute__((constructor)) static void places(void) {
  wchar_t own[2048], here[2048], p[2100]; DWORD k = GetEnvironmentVariableW(L"LOCALAPPDATA", own, 2048); if (!k || k >= 2048 || !GetModuleFileNameW(NULL, here, 2048)) return;
  *wcsrchr(here, '\\') = 0; set(L"BLOODCRAFT_SOCKET", own, L"\\Bloodcraft\\game.sock");
  swprintf(p, 2100, L"%ls\\prebuilt", here); if (GetFileAttributesW(p) == INVALID_FILE_ATTRIBUTES) return;
  set(L"BLOODCRAFT_HOME", own, L"\\Bloodcraft"); set(L"BLOODCRAFT_GAME", here, L"\\Bloodcraft.exe");
}
#else
int32_t bk_call(const uint8_t *p, size_t pn, const uint8_t *b, size_t n) { (void)p; (void)pn; (void)b; (void)n; return -1; }
int32_t bk_hear(int32_t k, uint8_t *b, size_t n) { (void)k; (void)b; (void)n; return 0; }
void bk_over(int32_t k) { (void)k; }
#endif
