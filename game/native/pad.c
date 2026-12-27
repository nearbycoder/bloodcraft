// Controllers, through SDL's gamepads: any brand it knows, plugged in and out at any time, several at once. The one
// last touched is the one that plays. A remote or a board of buttons counts as one too, but only two sticks can do all
// there is, so whoever wants to put another way to play aside asks for those. What the buttons mean is decided in pad.blood.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { MOST = 8, BUTTONS = 26 };
typedef struct { SDL_Gamepad *g; SDL_JoystickID id; uint32_t was; uint32_t far; float rest[6]; int sticks; } Pad;
static Pad pads[MOST]; static int n_pads, now = -1; static uint32_t turns; static int begun;
static int only_made;    // in a hidden game: never listen to what is really plugged in

static void take(SDL_JoystickID id) {
  if (n_pads == MOST || (only_made && !SDL_IsJoystickVirtual(id))) return;
  for (int i = 0; i < n_pads; i++) if (pads[i].id == id) return;
  SDL_Gamepad *g = SDL_OpenGamepad(id); if (!g) return;
  Pad *p = &pads[n_pads++]; memset(p, 0, sizeof *p); p->g = g; p->id = id;
  for (int i = 0; i < 6; i++) p->rest[i] = SDL_GetGamepadAxis(g, (SDL_GamepadAxis)i) / 32767.0f;
  p->sticks = 1; for (int i = 0; i < 4; i++) if (!SDL_GamepadHasAxis(g, (SDL_GamepadAxis)i)) p->sticks = 0;
  // It takes over from one with only buttons at once, so that its own are drawn from the start.
  if (p->sticks && now >= 0 && !pads[now].sticks) { now = n_pads - 1; turns++; }
}
static void drop(SDL_JoystickID id) {
  for (int i = 0; i < n_pads; i++) if (pads[i].id == id) {
    SDL_CloseGamepad(pads[i].g); pads[i] = pads[--n_pads];
    if (now == i) { now = -1; turns++; } else if (now == n_pads) now = i;
  }
}
static int begin(int hidden) {
  if (begun) return begun > 0;
  only_made = hidden;
  if (hidden) { SDL_SetHint(SDL_HINT_JOYSTICK_HIDAPI, "0"); SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1"); }
  if (!SDL_InitSubSystem(SDL_INIT_GAMEPAD)) { begun = -1; return 0; }
  int k = 0; SDL_JoystickID *ids = SDL_GetGamepads(&k); for (int i = 0; ids && i < k; i++) take(ids[i]);
  SDL_free(ids); begun = 1; return 1;
}
// From hs_pump, which sees every event.
void pad_event(const SDL_Event *e) {
  if (begun < 1) return;
  if (e->type == SDL_EVENT_GAMEPAD_ADDED) take(e->gdevice.which);
  else if (e->type == SDL_EVENT_GAMEPAD_REMOVED) drop(e->gdevice.which);
}
static uint32_t buttons(SDL_Gamepad *g) { uint32_t b = 0; for (int i = 0; i < BUTTONS; i++) if (SDL_GetGamepadButton(g, (SDL_GamepadButton)i)) b |= 1u << i; return b; }

// m: the six axes, buttons (low and high sixteen), SDL's type, how many are plugged in, a number that changes when another
// one takes over, charge in percent or -1, whether any of them has two sticks. Answers whether one is in hand.
int32_t hs_pad(int32_t hidden, float *m, size_t n) {
  if (n < 13 || (hidden && !begun) || !begin(hidden)) return 0;
  for (int i = 0; i < n_pads; i++) {
    // Only something new counts, so one lying on its trigger doesn't take over again and again.
    uint32_t b = buttons(pads[i].g), far = 0;
    // Some triggers and worn sticks don't rest at zero.
    for (int a = 0; a < 6; a++) { float v = SDL_GetGamepadAxis(pads[i].g, (SDL_GamepadAxis)a) / 32767.0f - pads[i].rest[a]; if (v > 0.5f || v < -0.5f) far |= 1u << a; }
    int used = (b & ~pads[i].was) || (far & ~pads[i].far); pads[i].was = b; pads[i].far = far;
    if ((used || now < 0) && now != i) { if (now >= 0) SDL_RumbleGamepad(pads[now].g, 0, 0, 0); now = i; turns++; if (used) break; }
  }
  m[9] = (float)n_pads; m[10] = (float)(turns & 0xffff); m[12] = 0.0f; for (int i = 0; i < n_pads; i++) if (pads[i].sticks) m[12] = 1.0f;
  if (now < 0) return 0;
  Pad *p = &pads[now]; for (int a = 0; a < 6; a++) m[a] = SDL_GetGamepadAxis(p->g, (SDL_GamepadAxis)a) / 32767.0f;
  m[6] = (float)(p->was & 0xffff); m[7] = (float)(p->was >> 16); m[8] = (float)SDL_GetGamepadType(p->g);
  int left = -1; SDL_GetGamepadPowerInfo(p->g, &left); m[11] = (float)left; return 1;
}
int32_t hs_pad_name(uint8_t *o, size_t n) { const char *t = now < 0 ? NULL : SDL_GetGamepadName(pads[now].g); size_t k = t ? strlen(t) : 0; if (k > n) k = n; if (k) memcpy(o, t, k); return (int32_t)k; }
void hs_rumble(float low, float high, int32_t ms) {
  if (now < 0) return;
  low = low < 0 ? 0 : low > 1 ? 1 : low; high = high < 0 ? 0 : high > 1 ? 1 : high;
  SDL_RumbleGamepad(pads[now].g, (Uint16)(low * 65535), (Uint16)(high * 65535), ms < 0 ? 0 : (Uint32)ms);
}

// ---- made up ones, for tests in a hidden game: they live in this program and the computer never hears of them ----
static struct { SDL_JoystickID id; SDL_Joystick *j; } made[4]; static int n_made; static float shook[2]; static int shakes;
static bool SDLCALL shake(void *u, Uint16 low, Uint16 high) { (void)u; shook[0] = low / 65535.0f; shook[1] = high / 65535.0f; if (low || high) shakes++; return true; }
// brand: 0 Xbox, 1 PlayStation, 2 Nintendo, 3 a remote: buttons and no sticks. Answers its number, or -1.
int32_t hs_pad_make(int32_t brand) {
  static const Uint16 who[4][2] = {{0x045e, 0x0b12}, {0x054c, 0x0ce6}, {0x057e, 0x2009}, {0x045e, 0x0291}}; if (n_made == 4 || brand < 0 || brand > 3 || !begin(1) || !only_made) return -1;
  SDL_VirtualJoystickDesc d; SDL_INIT_INTERFACE(&d); d.type = SDL_JOYSTICK_TYPE_GAMEPAD; d.vendor_id = who[brand][0]; d.product_id = who[brand][1]; d.naxes = brand == 3 ? 0 : 6; d.nbuttons = BUTTONS;
  d.button_mask = (1u << BUTTONS) - 1; d.axis_mask = brand == 3 ? 0 : 63; d.name = brand == 3 ? "Made up remote" : "Made up controller"; d.Rumble = shake;
  SDL_JoystickID id = SDL_AttachVirtualJoystick(&d); if (!id) { fprintf(stderr, "controller: %s\n", SDL_GetError()); return -1; }
  made[n_made].id = id; made[n_made].j = SDL_OpenJoystick(id); if (!made[n_made].j) return -1;
  for (int a = 4; a < d.naxes; a++) SDL_SetJoystickVirtualAxis(made[n_made].j, a, -32768); // a trigger rests at its lowest
  SDL_UpdateJoysticks(); take(id); return n_made++;
}
// what: 0 to 5 an axis from -1 to 1 (a trigger from 0), from 100 a button.
void hs_pad_move(int32_t i, int32_t what, float v) {
  if (i < 0 || i >= n_made || !made[i].j) return;
  if (what >= 100) SDL_SetJoystickVirtualButton(made[i].j, what - 100, v > 0.5f);
  else if (what >= 4) SDL_SetJoystickVirtualAxis(made[i].j, what, (Sint16)(v * 65535.0f - 32768.0f)); else if (what >= 0) SDL_SetJoystickVirtualAxis(made[i].j, what, (Sint16)(v * 32767.0f));
}
void hs_pad_unplug(int32_t i) { if (i < 0 || i >= n_made || !made[i].j) return; SDL_CloseJoystick(made[i].j); made[i].j = NULL; SDL_DetachVirtualJoystick(made[i].id); }
// How it was last shaken, and how often.
int32_t hs_pad_shaken(float *m, size_t n) { if (n >= 2) { m[0] = shook[0]; m[1] = shook[1]; } return shakes; }
