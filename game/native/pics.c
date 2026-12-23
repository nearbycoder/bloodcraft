// Pictures from texture packs that aren't blocks. Each sheet has a texture unit of its own.
#define GL_GLEXT_PROTOTYPES
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#include <stddef.h>
#include <stdint.h>

extern const int32_t hg_at_pics0, hg_at_pics1, hg_at_mirror, hg_at_cards; // the list of units is in gfx.c

void hk_send(int32_t sheet, int32_t size, int32_t layers, const uint8_t *px, size_t n) {
  static GLuint t[4];
  if (sheet < 0 || sheet > 3 || size < 1 || layers < 1 || n < (size_t)size * size * 4 * layers) return;
  if (!t[sheet]) glGenTextures(1, &t[sheet]);
  static const int32_t *const at[4] = {&hg_at_pics0, &hg_at_pics1, &hg_at_mirror, &hg_at_cards};
  glActiveTexture(GL_TEXTURE0 + *at[sheet]); glBindTexture(GL_TEXTURE_2D_ARRAY, t[sheet]);
  glTexImage3D(GL_TEXTURE_2D_ARRAY, 0, GL_RGBA8, size, size, layers, 0, GL_RGBA, GL_UNSIGNED_BYTE, px); glGenerateMipmap(GL_TEXTURE_2D_ARRAY);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
  glActiveTexture(GL_TEXTURE0);
}

// Draws `n` corners a shader makes from gl_VertexID over what is there: a value of a half leaves it as it was,
// less darkens and more lightens. Alpha is left alone.
void hk_draw(int32_t n) {
  static GLuint va; if (!va) glGenVertexArrays(1, &va); glBindVertexArray(va);
  GLboolean blend = glIsEnabled(GL_BLEND), cull = glIsEnabled(GL_CULL_FACE), depth = glIsEnabled(GL_DEPTH_TEST), write; GLint src, dst, sa, da, fn;
  glGetBooleanv(GL_DEPTH_WRITEMASK, &write); glGetIntegerv(GL_BLEND_SRC_RGB, &src); glGetIntegerv(GL_BLEND_DST_RGB, &dst);
  glGetIntegerv(GL_BLEND_SRC_ALPHA, &sa); glGetIntegerv(GL_BLEND_DST_ALPHA, &da); glGetIntegerv(GL_DEPTH_FUNC, &fn);
  glEnable(GL_BLEND); glDisable(GL_CULL_FACE); glEnable(GL_DEPTH_TEST); glDepthMask(0); glDepthFunc(GL_LEQUAL); glColorMask(1, 1, 1, 0);
  glBlendFunc(GL_DST_COLOR, GL_SRC_COLOR);
  glDrawArrays(GL_TRIANGLES, 0, n);
  glColorMask(1, 1, 1, 1); glDepthFunc(fn); glDepthMask(write); glBlendFuncSeparate(src, dst, sa, da);
  if (!blend) glDisable(GL_BLEND); if (cull) glEnable(GL_CULL_FACE); if (!depth) glDisable(GL_DEPTH_TEST);
}
