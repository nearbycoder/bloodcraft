// What a Mac opens in Bloodcraft.app. An app has to begin with a program, and ours begins with a script,
// Resources/Bloodcraft, which gets the player's folder ready and then becomes the game.
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int n, char **v) {
  char me[PATH_MAX], at[PATH_MAX], script[PATH_MAX + 32]; uint32_t size = sizeof me; char **a = calloc((size_t)n + 2, sizeof *a);
  if (!a || _NSGetExecutablePath(me, &size) || !realpath(me, at)) return 1;
  for (int i = 0; i < 2; i++) { char *s = strrchr(at, '/'); if (!s) return 1; *s = 0; }
  snprintf(script, sizeof script, "%s/Resources/Bloodcraft", at); a[0] = "bash"; a[1] = script; for (int i = 1; i < n; i++) a[i + 1] = v[i];
  execv("/bin/bash", a); perror(script); return 1;
}
