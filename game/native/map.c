// The map's share of the shim: one array texture of tiles, the quads that show them, and pictures
// for the gallery. It keeps its own buffers so the interface can change its vertex layout freely.
#define GL_GLEXT_PROTOTYPES
#include <SDL3/SDL.h>
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#include <stdint.h>

extern const int32_t hg_at_tiles, hg_at_pic; // the list of units is in gfx.c

#define SIDE 128
#define MOST 2048
static GLuint tiles; static int layers;

// Room for n tiles of 128 by 128.
void hm_tiles(int32_t n) {
  if (tiles) return; layers = n;
  glGenTextures(1, &tiles); glActiveTexture(GL_TEXTURE0 + hg_at_tiles); glBindTexture(GL_TEXTURE_2D_ARRAY, tiles);
  glTexImage3D(GL_TEXTURE_2D_ARRAY, 0, GL_RGBA8, SIDE, SIDE, n, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}
// Sends part of a tile; d is always the whole tile.
void hm_tile(int32_t i, int32_t x, int32_t y, int32_t w, int32_t h, const uint8_t *d, size_t n) {
  if (!tiles || i < 0 || i >= layers || n < SIDE * SIDE * 4 || x < 0 || y < 0 || w < 1 || h < 1 || x + w > SIDE || y + h > SIDE) return;
  glActiveTexture(GL_TEXTURE0 + hg_at_tiles); glBindTexture(GL_TEXTURE_2D_ARRAY, tiles); glPixelStorei(GL_UNPACK_ROW_LENGTH, SIDE);
  glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, x, y, i, w, h, 1, GL_RGBA, GL_UNSIGNED_BYTE, d + (y * SIDE + x) * 4); glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
}
// Quads of pos2 uv2 color4 layer1.
void hm_draw(const float *d, size_t n) {
  static GLuint va, vb, ib; size_t q = n / 36; if (!q) return; if (q > MOST) q = MOST;
  if (!va) {
    glGenVertexArrays(1, &va); glGenBuffers(1, &vb); glGenBuffers(1, &ib); glBindVertexArray(va); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, ib);
    static uint16_t o[MOST * 6]; static const uint8_t c[6] = {0, 1, 2, 0, 2, 3}; for (int i = 0; i < MOST * 6; i++) o[i] = (uint16_t)(i / 6 * 4 + c[i % 6]);
    glBufferData(GL_ELEMENT_ARRAY_BUFFER, sizeof o, o, GL_STATIC_DRAW); glBindBuffer(GL_ARRAY_BUFFER, vb);
    static const int sz[4] = {2, 2, 4, 1}; intptr_t at = 0; for (int i = 0; i < 4; i++) { glEnableVertexAttribArray(i); glVertexAttribPointer(i, sz[i], GL_FLOAT, GL_FALSE, 36, (void *)at); at += sz[i] * 4; }
  }
  glBindVertexArray(va); glActiveTexture(GL_TEXTURE0 + hg_at_tiles); glBindTexture(GL_TEXTURE_2D_ARRAY, tiles);
  glBindBuffer(GL_ARRAY_BUFFER, vb); glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(q * 144), d, GL_STREAM_DRAW);
  glDrawElements(GL_TRIANGLES, (GLsizei)(q * 6), GL_UNSIGNED_SHORT, 0);
}
// Pictures for the gallery, one plain texture each.
static GLuint pics[16];
void hm_pic(int32_t i, int32_t w, int32_t h, const uint8_t *d, size_t n) {
  if (i < 0 || i > 15 || w < 1 || h < 1 || n < (size_t)w * h * 4) return;
  if (!pics[i]) glGenTextures(1, &pics[i]); glActiveTexture(GL_TEXTURE0 + hg_at_pic); glBindTexture(GL_TEXTURE_2D, pics[i]);
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, d);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, 2); glGenerateMipmap(GL_TEXTURE_2D);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}
void hm_pic_use(int32_t i) { if (i >= 0 && i < 16 && pics[i]) { glActiveTexture(GL_TEXTURE0 + hg_at_pic); glBindTexture(GL_TEXTURE_2D, pics[i]); } }
void hm_pic_free(void) { for (int i = 0; i < 16; i++) if (pics[i]) { glDeleteTextures(1, &pics[i]); pics[i] = 0; } }
