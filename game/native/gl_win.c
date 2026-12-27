// The lookup that gl_win.h speaks of. Empty on every other system.
#ifdef _WIN32
#define GL_WIN_ITSELF
#include <SDL3/SDL.h>
#include "gl_win.h"
#define X(f) __typeof__(&f) win_##f;
GL_CALLS(X)
#undef X
const char *gl_ready(void) {
#define X(f) if (!(win_##f = (__typeof__(&f))SDL_GL_GetProcAddress(#f))) return #f;
  GL_CALLS(X)
#undef X
  return NULL;
}
#else
typedef int gl_win_is_for_windows;
#endif
