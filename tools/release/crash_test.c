// crash_test   Checks plug.c by itself: a plugin that crashes, never ends, recurses for ever or eats memory is stopped, again and
// again, and the program goes on. Built twice from this file:
//   cc -shared -fPIC -DPLUGIN -o bad.so tools/release/crash_test.c; cc -o crash_test tools/release/crash_test.c -ldl -lpthread; ./crash_test ./bad.so
#ifdef PLUGIN
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef const uint8_t *(*ask_t)(const uint8_t *, size_t, size_t *);
static ask_t ask; static volatile int zero;
void plugin_bind(uint64_t t) { ask = (ask_t)((void **)t)[6]; }
__attribute__((noinline)) static int deep(volatile int n) { volatile char room[256]; room[n % 256] = (char)n; return n < 0 ? 0 : deep(n + 1) + room[n % 256]; }
int32_t plugin_event(const uint8_t *e, size_t n) {
  size_t an; (void)n;
  switch (e[0]) {
  case 'a': { const uint8_t *r = ask((const uint8_t *)"q", 1, &an); return an == 2 && !memcmp(r, "ok", 2) ? 7 : 0; }
  case 'n': *(volatile int *)(uintptr_t)zero = 1; break;
  case 't': __builtin_trap();
  case 'b': abort();
  case 'd': return deep(0);
  case 'l': for (;;) zero = 0;
  case 'q': for (;;) ask((const uint8_t *)"q", 1, &an);
  case 'm': for (;;) { volatile char *p = malloc(1 << 20); for (int i = 0; p && i < 1 << 20; i += 4096) p[i] = 1; }
  }
  return 7;
}
#else
#include "../../game/native/confine.c"
#include "../../game/native/limits.c"
#include "../../game/native/plug.c"
size_t ha_path(char *to, size_t room) { const char *p = getenv("PATH"); int k = snprintf(to, room, "%s", p ? p : ""); return k > 0 ? (size_t)k : 0; }
int main(int n, char **v) {
  static const struct { char how; int want; const char *what; } all[] = {
    {'o', DONE, "a plain one"}, {'a', DONE, "one that asks"}, {'l', SLOW, "an endless loop"}, {'d', CRASHED, "endless recursion"}, {'n', CRASHED, "a null pointer"},
    {'t', CRASHED, "a trap"}, {'d', CRASHED, "endless recursion again"}, {'b', CRASHED, "abort"}, {'l', SLOW, "an endless loop after that"}, {'m', GREEDY, "one that eats memory"}, {'d', CRASHED, "and once more"}, {'a', DONE, "one that asks"} };
  int bad = 0; if (n < 2) return 2;
  for (size_t i = 0; i < sizeof all / sizeof *all; i++) {
    uint8_t err[256]; uint32_t el = 0; uint64_t h = hp_open((B)v[1], strlen(v[1]), (uint32_t)i, err, sizeof err, &el);
    if (!h) { printf("%.*s\n", (int)el, err); return 1; }
    int r = hp_event(h, (B)&all[i].how, 1), turns = 0; while (r == ASKING && turns++ < 100) r = hp_answer(h, (B)"ok", 2);
    printf("%s %s: %d\n", r == all[i].want ? "ok  " : "FAIL", all[i].what, r); fflush(stdout); bad |= r != all[i].want; hp_close(h);
  }
  return bad;
}
#endif
