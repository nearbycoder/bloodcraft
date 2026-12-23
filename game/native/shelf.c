// Small pictures for the settings: one of each shader file, and a live copy of the view.
#define GL_GLEXT_PROTOTYPES
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#include <stddef.h>
#include <stdint.h>

extern const int32_t hg_at_shelf, hg_at_live, hg_at_half; // the list of units is in gfx.c

enum { W = 480, H = 270, PICS = 24, LW = 960, LH = 540 };
static GLuint shelf, live, fb[2], half; static int hw, hh;
extern uint32_t hg_stage(int32_t *w, int32_t *h); // in host.c

static void array(GLuint *t, int unit, int w, int h, int n, int levels) {
  glActiveTexture((GLenum)(GL_TEXTURE0 + unit)); if (*t) return;
  glGenTextures(1, t); glBindTexture(GL_TEXTURE_2D_ARRAY, *t); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_LEVEL, levels - 1);
  for (int i = 0; i < levels; i++) glTexImage3D(GL_TEXTURE_2D_ARRAY, i, GL_RGBA8, w >> i, h >> i, n, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, levels > 1 ? GL_LINEAR_MIPMAP_LINEAR : GL_LINEAR); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}
int32_t hd_shelve(int32_t at, int32_t w, int32_t h, const uint8_t *px, size_t n) {
  if (at < 0 || at >= PICS || w != W || h != H || n < (size_t)W * H * 4) return 0;
  array(&shelf, hg_at_shelf, W, H, PICS, 4); glBindTexture(GL_TEXTURE_2D_ARRAY, shelf);
  glPixelStorei(GL_UNPACK_ALIGNMENT, 4); glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, 0, 0, at, W, H, 1, GL_RGBA, GL_UNSIGNED_BYTE, px); glGenerateMipmap(GL_TEXTURE_2D_ARRAY);
  glActiveTexture(GL_TEXTURE0); return 1;
}
static void onto(GLuint t, int layer) { glBindFramebuffer(GL_DRAW_FRAMEBUFFER, fb[1]); glFramebufferTextureLayer(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, t, 0, layer); }
// Copies the finished view, before the interface is drawn on it: layer 0 all of it, layer 1 its middle, each pixel
// four times as large. With `at` of 0 or more the whole view also goes on the shelf there.
void hd_peek(int32_t at) {
  int32_t w, h; GLuint from = hg_stage(&w, &h); if (!from || w < 16 || h < 16) return;
  GLboolean cut = glIsEnabled(GL_SCISSOR_TEST); GLint draw, read; glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &draw); glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &read); glDisable(GL_SCISSOR_TEST);
  if (!fb[0]) glGenFramebuffers(2, fb);
  array(&live, hg_at_live, LW, LH, 2, 1); glBindTexture(GL_TEXTURE_2D_ARRAY, live);
  int cw = w, ch = w * LH / LW; if (ch > h) { ch = h; cw = h * LW / LH; }
  int x = (w - cw) / 2, y = (h - ch) / 2; GLuint src = from;
  if (cw > LW * 2) { // one step in between, or a very large view would sparkle
    glActiveTexture(GL_TEXTURE0 + hg_at_half); if (!half) glGenTextures(1, &half); glBindTexture(GL_TEXTURE_2D, half);
    if (hw != cw / 2 || hh != ch / 2) { hw = cw / 2; hh = ch / 2; glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, hw, hh, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); }
    glBindFramebuffer(GL_FRAMEBUFFER, fb[0]); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, half, 0);
    glBindFramebuffer(GL_READ_FRAMEBUFFER, from); glBlitFramebuffer(x, y, x + cw, y + ch, 0, 0, hw, hh, GL_COLOR_BUFFER_BIT, GL_LINEAR);
    src = fb[0]; x = y = 0; cw = hw; ch = hh;
  }
  onto(live, 0); glBindFramebuffer(GL_READ_FRAMEBUFFER, src); glBlitFramebuffer(x, y, x + cw, y + ch, 0, LH, LW, 0, GL_COLOR_BUFFER_BIT, GL_LINEAR);
  if (at >= 0 && at < PICS) {
    array(&shelf, hg_at_shelf, W, H, PICS, 4); glBindTexture(GL_TEXTURE_2D_ARRAY, shelf); onto(shelf, at);
    glBlitFramebuffer(x, y, x + cw, y + ch, 0, H, W, 0, GL_COLOR_BUFFER_BIT, GL_LINEAR); glActiveTexture(GL_TEXTURE0 + hg_at_shelf); glGenerateMipmap(GL_TEXTURE_2D_ARRAY);
  }
  int zw = LW / 4 < w ? LW / 4 : w, zh = zw * LH / LW, zx = (w - zw) / 2, zy = (h - zh) / 2;
  onto(live, 1); glBindFramebuffer(GL_READ_FRAMEBUFFER, from); glBlitFramebuffer(zx, zy, zx + zw, zy + zh, 0, LH, LW, 0, GL_COLOR_BUFFER_BIT, GL_NEAREST);
  glBindFramebuffer(GL_DRAW_FRAMEBUFFER, (GLuint)draw); glBindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)read); glActiveTexture(GL_TEXTURE0); if (cut) glEnable(GL_SCISSOR_TEST);
}
