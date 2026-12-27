// Stops builds the moment they start and counts the ones that go on. Run by tools/walls.sh.
#include "../game/native/plug.c"
size_t ha_path(char *to, size_t room) { const char *p = getenv("PATH"); int k = snprintf(to, room, "%s", p ? p : ""); return k > 0 ? (size_t)k : 0; }
static void swallow(int s) { (void)s; }
int main(int n, char **v) {
  if (n < 2) return 2;
  char log[4096]; snprintf(log, sizeof log, "%s/log", v[1]); setenv("HOME", v[1], 1); signal(SIGTERM, swallow); int p[60], on = 0;
  for (int i = 0; i < 60; i++) { p[i] = hp_build((B)v[1], strlen(v[1]), (B)"x", 1, (B)"o", 1, (B)log, strlen(log), 1); if (i % 3) usleep(i * 40); hp_stop(p[i]); }
  for (int k = 0; k < 300; k++) { on = 0; for (int i = 0; i < 60; i++) if (p[i] && hp_built(p[i]) != -1) p[i] = 0; else if (p[i]) on++; if (!on) return 0; usleep(10000); }
  for (int i = 0; i < 60; i++) if (p[i]) kill(-p[i], SIGKILL);
  printf("%d of 60 went on\n", on); return 1;
}
