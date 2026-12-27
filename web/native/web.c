// What a browser needs around the game: a start, a wait for the next picture, and the few calls Blood expects of a computer.
#include <SDL3/SDL.h>
#include <emscripten.h>
#include <emscripten/html5.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/random.h>
#include <sys/stat.h>
#include <unistd.h>
int32_t hw_start(void);
// Until the browser is ready for another picture, and later where the player wants fewer of them than the screen shows. A
// page behind another tab gets none: the game hears of it at once, to save, and is asked now and then from there on.
extern double hw_not_before; // in game/native/display.c
EM_ASYNC_JS(int32_t, wait_picture, (double ms, int wants), {
  Module.frame(wants);
  const until = performance.now() + ms;
  do await new Promise(go => {
    if (document.hidden) { setTimeout(go, 200); return; }
    const on = () => { document.removeEventListener("visibilitychange", on); go(); };
    document.addEventListener("visibilitychange", on); requestAnimationFrame(on);
  }); while (performance.now() < until && !document.hidden);
  return Module.lost | (document.hidden ? 2 : 0);
});
double hw_waited; // see gl.h
static void tell(Uint32 what) { SDL_Event e; SDL_zero(e); e.type = what; SDL_PushEvent(&e); }
void hw_wait_picture(void) {
  static int told, back; SDL_Window *w = SDL_GL_GetCurrentWindow();
  double from = emscripten_get_now(); int now = wait_picture(hw_not_before - (double)SDL_GetTicksNS() / 1e6 - 2, w && SDL_GetWindowRelativeMouseMode(w));
  hw_waited += emscripten_get_now() - from;
  // SDL calls it a hidden window, which on a computer is no reason to save.
  if ((now >> 1) != back) { back = now >> 1; tell(back ? SDL_EVENT_WILL_ENTER_BACKGROUND : SDL_EVENT_DID_ENTER_FOREGROUND); }
  if (!(now & 1) || told) return;
  told = 1; tell(SDL_EVENT_RENDER_DEVICE_RESET); tell(SDL_EVENT_WILL_ENTER_BACKGROUND); // as a phone says it: see life.c
}
extern void (*hs_anew)(void); // in life.c
EM_ASYNC_JS(void, start_over, (void), { await Module.anew(); await new Promise(() => {}); });
EM_JS(void, ended, (int code), { Module.ended(code); });
int main(void) {
  chdir("/game"); setenv("BLOODCRAFT_HOME", ".", 1); setenv("HOME", "/game", 1);
  mkdir("tmp", 0700); setenv("TMPDIR", "/game/tmp", 1);
  SDL_SetHint(SDL_HINT_EMSCRIPTEN_ASYNCIFY, "0"); // SDL would wait by itself, in places that cannot be left; hs_swap does it
  hs_anew = start_over; int r = hw_start(); ended(r); return r;
}
long getrandom(void *p, unsigned long n, unsigned f) { (void)f; for (unsigned long k = 0; k < n; k += 256) if (getentropy((char *)p + k, n - k < 256 ? n - k : 256)) return -1; return (long)n; }
// Blood wants these back 64 bits wide.
int64_t blood_c_pread(int f, void *p, size_t n, int64_t at) { return pread(f, p, n, at); }
int64_t blood_c_readlink(const char *a, char *b, size_t n) { return readlink(a, b, n); }
int64_t blood_c_getcwd(char *b, size_t n) { return getcwd(b, n) ? (int64_t)(uintptr_t)b : 0; }
