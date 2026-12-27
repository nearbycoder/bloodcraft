// Fingers, and what a screen that is touched says about itself: how dense it is, which edges a notch or a home bar
// takes, and the system's own keyboard. game/gestures.blood makes gestures of what is noted here.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <string.h>

enum { DOWN, MOVE, UP, LOST, ALL_LOST };
#define MADE_UP 0xb100dcafeull   // the touch device of a test; only a game without a window hears it
#define MOST 128
typedef struct { float id, kind, x, y, t; } Note;
static Note notes[MOST]; static int noted;
static SDL_FingerID known[10]; static uint8_t busy[10];
static int made_part;
static int hidden_too, keys_up; static float made_density, made_edge[4];
#define PEN ((SDL_FingerID)-9)    // among the fingers
#if defined(SDL_PLATFORM_ANDROID) || defined(SDL_PLATFORM_IOS)
static int glass = 1;
#else
static int glass;    // a phone or a tablet, or a computer pretending to be one
#endif

static void note(int id, int kind, float x, float y, uint64_t ns) {
  float t = (float)((ns / 1000000u) % 3600000u) / 1000.0f;
  // Moves of one finger within a frame are one move, so many fingers never push out a finger's end.
  if (kind == MOVE) for (int i = noted - 1; i >= 0; i--) if ((int)notes[i].id == id) { if ((int)notes[i].kind == MOVE) { notes[i].x = x; notes[i].y = y; notes[i].t = t; return; } break; }
  if (noted < MOST) notes[noted++] = (Note){(float)id, (float)kind, x, y, t};
}
static void let_go(uint64_t ns) { memset(busy, 0, sizeof busy); if (noted == MOST) noted--; note(-1, ALL_LOST, 0, 0, ns); }

void touch_begin(int hidden) {
  hidden_too = hidden;
  // A finger is a finger: no made-up mouse beside it. On a phone a pen is one more finger, at a desk it stays the mouse it
  // has always been.
  SDL_SetHint(SDL_HINT_TOUCH_MOUSE_EVENTS, "0"); SDL_SetHint(SDL_HINT_MOUSE_TOUCH_EVENTS, "0"); SDL_SetHint(SDL_HINT_PEN_TOUCH_EVENTS, "0");
  if (glass) SDL_SetHint(SDL_HINT_PEN_MOUSE_EVENTS, "0");
}
void touch_frame(void) { noted = 0; }
// One finger, or the pen, at x, y in pixels. The first to land has the first place among the ten that is free.
static void finger(SDL_FingerID id, int kind, float x, float y, uint64_t ns) {
  int at = -1;
  for (int i = 0; i < 10; i++) if (busy[i] && known[i] == id) at = i;
  if (kind == DOWN && at < 0) { for (int i = 0; i < 10 && at < 0; i++) if (!busy[i]) at = i; if (at < 0) return; busy[at] = 1; known[at] = id; }
  if (at < 0) return;
  if (kind == UP || kind == LOST) busy[at] = 0;
  note(at, kind, x, y, ns);
}
void touch_event(const SDL_Event *e) {
  switch (e->type) {
  // Hovering says nothing; only the tip on the glass counts.
  case SDL_EVENT_PEN_DOWN: case SDL_EVENT_PEN_UP: case SDL_EVENT_PEN_MOTION: {
    if (!glass) return;
    SDL_Window *win = SDL_GL_GetCurrentWindow(); float k = win ? SDL_GetWindowPixelDensity(win) : 1; if (k <= 0) k = 1;
    if (e->type == SDL_EVENT_PEN_MOTION) finger(PEN, MOVE, e->pmotion.x * k, e->pmotion.y * k, e->pmotion.timestamp);
    else finger(PEN, e->type == SDL_EVENT_PEN_DOWN ? DOWN : UP, e->ptouch.x * k, e->ptouch.y * k, e->ptouch.timestamp);
    return;
  }
  case SDL_EVENT_PEN_PROXIMITY_OUT: if (glass) finger(PEN, LOST, 0, 0, e->pproximity.timestamp); return;
  case SDL_EVENT_FINGER_DOWN: case SDL_EVENT_FINGER_MOTION: case SDL_EVENT_FINGER_UP: case SDL_EVENT_FINGER_CANCELED: {
    const SDL_TouchFingerEvent *f = &e->tfinger;
    // A trackpad's fingers are not on the screen.
    if (f->touchID == MADE_UP ? !hidden_too : SDL_GetTouchDeviceType(f->touchID) != SDL_TOUCH_DEVICE_DIRECT) return;
    int w = 1, h = 1; SDL_Window *win = SDL_GL_GetCurrentWindow(); if (win) SDL_GetWindowSizeInPixels(win, &w, &h);
    int kind = e->type == SDL_EVENT_FINGER_DOWN ? DOWN : e->type == SDL_EVENT_FINGER_MOTION ? MOVE : e->type == SDL_EVENT_FINGER_UP ? UP : LOST;
    finger(f->fingerID, kind, f->x * w, f->y * h, f->timestamp); return;
  }
  // Another app, the notification shade or a call: whatever was held is held no longer.
  case SDL_EVENT_WINDOW_FOCUS_LOST: case SDL_EVENT_WINDOW_MINIMIZED: case SDL_EVENT_WINDOW_HIDDEN:
  case SDL_EVENT_WILL_ENTER_BACKGROUND: case SDL_EVENT_DID_ENTER_BACKGROUND: let_go(SDL_GetTicksNS()); return;
  case SDL_EVENT_SCREEN_KEYBOARD_SHOWN: keys_up = 1; return;
  case SDL_EVENT_SCREEN_KEYBOARD_HIDDEN: keys_up = 0; return;
  }
}

// What the fingers did this frame, five numbers each: finger, kind, x and y in pixels, seconds. Answers how many.
int32_t hs_fingers(float *o, size_t n) { int k = noted; if ((size_t)k * 5 > n) k = (int)(n / 5); memcpy(o, notes, (size_t)k * sizeof(Note)); return k; }

// o: pixels to a point, then what the edges take in pixels (left, top, right, bottom), whether this is a phone or tablet,
// whether the system's keyboard is up, whether it has one, and whether other apps have a part of the screen.
void hs_glassy(float *o, size_t n) {
  if (n < 9) return;
  memset(o, 0, 9 * sizeof *o); o[0] = 1;
  SDL_Window *win = SDL_GL_GetCurrentWindow(); if (!win) return;
  float d = SDL_GetWindowDisplayScale(win); if (d > 0.2f) o[0] = d;
  SDL_Rect r; int w, h; float k = SDL_GetWindowPixelDensity(win); if (k <= 0) k = 1;
  if (SDL_GetWindowSize(win, &w, &h) && SDL_GetWindowSafeArea(win, &r)) { o[1] = r.x * k; o[2] = r.y * k; o[3] = (w - r.x - r.w) * k; o[4] = (h - r.y - r.h) * k; }
  // The system's own bars take a little of a whole screen as well.
  const SDL_DisplayMode *all = SDL_GetDesktopDisplayMode(SDL_GetDisplayForWindow(win));
  if (glass && all && SDL_GetWindowSize(win, &w, &h)) { float a = all->pixel_density > 0 ? all->pixel_density / k : 1; o[8] = w < all->w * a * 0.85f || h < all->h * a * 0.8f; }
  o[5] = (float)glass;
  o[6] = (float)keys_up; o[7] = SDL_HasScreenKeyboardSupport();
  if (made_density > 0) { o[0] = made_density; o[5] = 1; o[8] = (float)made_part; for (int i = 0; i < 4; i++) o[1 + i] = made_edge[i]; }
}
// A computer pretending to be such a screen, for tests and pictures.
void hs_pretend(float density, float l, float t, float r, float b, int32_t part) { made_part = part; made_density = density; glass = density > 0; made_edge[0] = l; made_edge[1] = t; made_edge[2] = r; made_edge[3] = b; }

// Asks for the system's keyboard for a field at x, y, w, h in pixels, or puts it away. SDL moves the view so the field stays in sight.
void hs_typing(int32_t on, float x, float y, float w, float h) {
  SDL_Window *win = SDL_GL_GetCurrentWindow(); if (!win || !SDL_HasScreenKeyboardSupport()) return;
  float k = SDL_GetWindowPixelDensity(win); if (k <= 0) k = 1;
  SDL_Rect r = {(int)(x / k), (int)(y / k), (int)(w / k), (int)(h / k)};
  if (on) { SDL_SetTextInputArea(win, &r, 0); if (!SDL_TextInputActive(win)) SDL_StartTextInput(win); } else if (SDL_TextInputActive(win)) SDL_StopTextInput(win);
}

// A finger that isn't there, sent the way a real one is. Only a game without a window can do it.
void hs_finger(int32_t kind, int32_t id, float x, float y) {
  if (!hidden_too) return;
  SDL_Event e; SDL_zero(e);
  if (kind == ALL_LOST) { e.type = SDL_EVENT_WINDOW_FOCUS_LOST; SDL_PushEvent(&e); return; }
  int w = 1, h = 1; SDL_Window *win = SDL_GL_GetCurrentWindow(); if (win) SDL_GetWindowSizeInPixels(win, &w, &h);
  if (id == 9) {    // the pen
    e.type = kind == DOWN ? SDL_EVENT_PEN_DOWN : kind == MOVE ? SDL_EVENT_PEN_MOTION : SDL_EVENT_PEN_UP;
    if (kind == MOVE) { e.pmotion.timestamp = SDL_GetTicksNS(); e.pmotion.x = x; e.pmotion.y = y; } else { e.ptouch.timestamp = SDL_GetTicksNS(); e.ptouch.x = x; e.ptouch.y = y; }
    SDL_PushEvent(&e); return;
  }
  e.type = kind == DOWN ? SDL_EVENT_FINGER_DOWN : kind == MOVE ? SDL_EVENT_FINGER_MOTION : kind == UP ? SDL_EVENT_FINGER_UP : SDL_EVENT_FINGER_CANCELED;
  e.tfinger.timestamp = SDL_GetTicksNS(); e.tfinger.touchID = MADE_UP; e.tfinger.fingerID = (SDL_FingerID)id + 1;
  e.tfinger.x = x / w; e.tfinger.y = y / h; e.tfinger.pressure = 1;
  SDL_PushEvent(&e);
}
