// Photographs for the menus: a few wide pictures in one array, and a small copy of the view.
#define GL_GLEXT_PROTOTYPES
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

extern const int32_t hg_at_wall; // the list of units is in gfx.c

enum { W = 960, H = 540, LAYERS = 12 };
static GLuint wall;
extern uint32_t hg_stage(int32_t *w, int32_t *h); // in host.c

// Puts a picture in a place on the wall. Smaller ones that divide its size evenly are enlarged with hard pixels.
int32_t hk_hang(int32_t at, int32_t w, int32_t h, const uint8_t *px, size_t n) {
  if (at < 0 || at >= LAYERS || w < 1 || h < 1 || W % w || H % h || W / w != H / h || n < (size_t)w * h * 4) return 0;
  int k = W / w; uint8_t *big = 0;
  if (k > 1) {
    if (!(big = malloc((size_t)W * H * 4))) return 0;
    for (int y = 0; y < h; y++) {
      uint8_t *row = big + (size_t)y * k * W * 4;
      for (int x = 0; x < w; x++) for (int i = 0; i < k; i++) memcpy(row + ((size_t)x * k + i) * 4, px + ((size_t)y * w + x) * 4, 4);
      for (int i = 1; i < k; i++) memcpy(row + (size_t)i * W * 4, row, (size_t)W * 4);
    }
    px = big;
  }
  glActiveTexture(GL_TEXTURE0 + hg_at_wall);
  if (!wall) {
    glGenTextures(1, &wall); glBindTexture(GL_TEXTURE_2D_ARRAY, wall); for (int i = 0; i < 6; i++) glTexImage3D(GL_TEXTURE_2D_ARRAY, i, GL_RGBA8, W >> i, H >> i, LAYERS, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_LEVEL, 5);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
  }
  glBindTexture(GL_TEXTURE_2D_ARRAY, wall);
  glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, 0, 0, at, W, H, 1, GL_RGBA, GL_UNSIGNED_BYTE, px); glGenerateMipmap(GL_TEXTURE_2D_ARRAY);
  glActiveTexture(GL_TEXTURE0); free(big); return 1;
}
void hk_strip(void) { if (wall) { glDeleteTextures(1, &wall); wall = 0; } }

// Copies the middle of the finished view, 960 by 540. Halving step by step keeps a 4K view from sparkling.
int32_t hk_snap(uint8_t *o, size_t n) {
  int32_t w, h; GLuint from = hg_stage(&w, &h); if (!from || w < 16 || h < 16 || n < (size_t)W * H * 4) return 0;
  int cw = w, ch = w * H / W; if (ch > h) { ch = h; cw = h * W / H; }
  int x = (w - cw) / 2, y = (h - ch) / 2; GLuint t[2] = {0}, f[2] = {0}, src = from; GLint was; glGetIntegerv(GL_ACTIVE_TEXTURE, &was);
  GLboolean cut = glIsEnabled(GL_SCISSOR_TEST); glDisable(GL_SCISSOR_TEST);
  glGenTextures(2, t); glGenFramebuffers(2, f); glActiveTexture(GL_TEXTURE0 + hg_at_wall); int k = 0, ok = 0;
  for (;;) {
    int last = cw <= W * 2, nw = last ? W : cw / 2, nh = last ? H : ch / 2;
    glBindTexture(GL_TEXTURE_2D, t[k]); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, nw, nh, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glBindFramebuffer(GL_DRAW_FRAMEBUFFER, f[k]);
    glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t[k], 0);
    if (glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) break;
    glBindFramebuffer(GL_READ_FRAMEBUFFER, src); glBlitFramebuffer(x, y, x + cw, y + ch, 0, 0, nw, nh, GL_COLOR_BUFFER_BIT, GL_LINEAR);
    src = f[k]; k ^= 1; x = y = 0; cw = nw; ch = nh; if (last) { ok = 1; break; }
  }
  if (ok) {
    glBindFramebuffer(GL_READ_FRAMEBUFFER, src); glPixelStorei(GL_PACK_ALIGNMENT, 4); glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, o);
    uint8_t row[W * 4]; for (int a = 0; a < H / 2; a++) { uint8_t *p = o + (size_t)a * W * 4, *q = o + (size_t)(H - 1 - a) * W * 4; memcpy(row, p, sizeof row); memcpy(p, q, sizeof row); memcpy(q, row, sizeof row); }
    for (size_t i = 3; i < (size_t)W * H * 4; i += 4) o[i] = 255;
  }
  glDeleteFramebuffers(2, f); glDeleteTextures(2, t); glActiveTexture((GLenum)was); if (cut) glEnable(GL_SCISSOR_TEST);
  glBindFramebuffer(GL_FRAMEBUFFER, from); return ok;
}
