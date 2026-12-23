// Turns two open-licensed fonts and our own icons into the distance-field atlas the game draws with.
//
//   cc -O2 tools/type/make.c -o .build/maketype $(pkg-config --cflags --libs freetype2 harfbuzz zlib) -lm
//   .build/maketype Commissioner.ttf wght=520,FLAR=60 Grenze.ttf wght=700 tools/type/signs.txt tools/type/wordmark.txt game/native/type.c
//
// Only needed to change the type or an icon; the result is committed. See docs/TYPE.md for the licenses.
#include <ft2build.h>
#include FT_FREETYPE_H
#include FT_MULTIPLE_MASTERS_H
#include <hb-ft.h>
#include <hb.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <zlib.h>

enum { W = 2048, MAXH = 2048, OVER = 8 };
typedef struct { int font, code, adv, left, top, x, y, w, h; uint8_t *px; } G;
static uint8_t atlas[W * MAXH]; static G g[2000]; static int gn; static uint8_t *out; static size_t on, cap;
static void put(const void *p, size_t n) { if (on + n > cap) out = realloc(out, cap = (on + n) * 2); memcpy(out + on, p, n); on += n; }
static void u16(int v) { uint8_t b[2] = {v & 255, v >> 8 & 255}; put(b, 2); }
static void u8(int v) { uint8_t b = (uint8_t)v; put(&b, 1); }

// Squared distance to the nearest zero along one line (Felzenszwalb and Huttenlocher).
static void edt(double *f, int n, double *d, int *v, double *z) {
  int k = 0; v[0] = 0; z[0] = -1e20; z[1] = 1e20;
  for (int q = 1; q < n; q++) {
    double s; while (1) { s = ((f[q] + (double)q * q) - (f[v[k]] + (double)v[k] * v[k])) / (2.0 * q - 2.0 * v[k]); if (s > z[k]) break; k--; }
    k++; v[k] = q; z[k] = s; z[k + 1] = 1e20;
  }
  k = 0; for (int q = 0; q < n; q++) { while (z[k + 1] < q) k++; d[q] = (double)(q - v[k]) * (q - v[k]) + f[v[k]]; }
}
static double *field(uint8_t *in, int w, int h, int want) {
  double *a = malloc(sizeof *a * w * h); int m = (w > h ? w : h) + 2; double *f = malloc(8 * m), *d = malloc(8 * m), *z = malloc(8 * (m + 1)); int *v = malloc(4 * m);
  for (int i = 0; i < w * h; i++) a[i] = in[i] == want ? 0 : 1e12;
  for (int x = 0; x < w; x++) { for (int y = 0; y < h; y++) f[y] = a[y * w + x]; edt(f, h, d, v, z); for (int y = 0; y < h; y++) a[y * w + x] = d[y]; }
  for (int y = 0; y < h; y++) { memcpy(f, a + y * w, 8 * w); edt(f, w, d, v, z); memcpy(a + y * w, d, 8 * w); }
  free(f); free(d); free(z); free(v); return a;
}
static void add(FT_Face f, int font, int code, int em, int spread) {
  int id = FT_Get_Char_Index(f, code); if (!id) return;
  FT_Set_Pixel_Sizes(f, 0, em * OVER); if (FT_Load_Glyph(f, id, FT_LOAD_NO_HINTING | FT_LOAD_NO_BITMAP)) return;
  G *q = &g[gn++]; q->font = font; q->code = code; q->adv = (int)lround(f->glyph->linearHoriAdvance / 65536.0 / (em * OVER) * 10000);
  FT_Render_Glyph(f->glyph, FT_RENDER_MODE_NORMAL); FT_Bitmap *b = &f->glyph->bitmap; if (!b->width) return;
  int l = (int)floor((double)f->glyph->bitmap_left / OVER) - spread, t = (int)ceil((double)f->glyph->bitmap_top / OVER) + spread;
  int r = (int)ceil((double)(f->glyph->bitmap_left + (int)b->width) / OVER) + spread, lo = (int)floor((double)(f->glyph->bitmap_top - (int)b->rows) / OVER) - spread;
  q->w = r - l; q->h = t - lo; q->left = l * 10000 / em; q->top = t * 10000 / em;
  int bw = q->w * OVER, bh = q->h * OVER, ox = f->glyph->bitmap_left - l * OVER, oy = t * OVER - f->glyph->bitmap_top;
  uint8_t *in = calloc(bw, bh); for (unsigned y = 0; y < b->rows; y++) for (unsigned x = 0; x < b->width; x++) in[(y + oy) * bw + x + ox] = b->buffer[y * b->pitch + x] > 127;
  double *a = field(in, bw, bh, 1), *c = field(in, bw, bh, 0); q->px = malloc(q->w * q->h);
  for (int y = 0; y < q->h; y++) for (int x = 0; x < q->w; x++) {
    double s = 0; for (int k = 0; k < 4; k++) { int i = (y * OVER + OVER / 2 - (k >> 1)) * bw + x * OVER + OVER / 2 - (k & 1); s += in[i] ? sqrt(c[i]) - 0.5 : 0.5 - sqrt(a[i]); }
    double v = 127.5 + s / 4 / OVER / spread * 127.5; q->px[y * q->w + x] = (uint8_t)(v < 0 ? 0 : v > 255 ? 255 : v + 0.5);
  }
  free(in); free(a); free(c);
}
// Sets a variable font to one weight: "wght=520,FLAR=60".
static void settle(FT_Library lib, FT_Face f, const char *want) {
  FT_MM_Var *mm; if (FT_Get_MM_Var(f, &mm)) return; FT_Fixed at[16];
  for (unsigned i = 0; i < mm->num_axis && i < 16; i++) {
    char tag[5] = {mm->axis[i].tag >> 24, mm->axis[i].tag >> 16, mm->axis[i].tag >> 8, mm->axis[i].tag, 0}; const char *s = strstr(want, tag);
    at[i] = s ? (FT_Fixed)(atof(s + 5) * 65536) : mm->axis[i].def;
  }
  FT_Set_Var_Design_Coordinates(f, mm->num_axis, at); FT_Done_MM_Var(lib, mm);
}

/* Icons: one to a line, `name  part  part ...`, on a square of 24 with y down. A part is a letter and numbers:
     d x y r             a disc                     o x y r w            a ring of width w
     b x y w h r         a box with round corners   p x y x y x y ...    a filled shape with straight sides
     c x y w x y w       a cut: a straight stroke from one width to another, its ends square
     a x y r from to w   part of a ring, degrees clockwise from the top
   A minus before the letter takes the part away from what came before it. */
static double away(double x, double y, double ax, double ay, double bx, double by) { double dx = bx - ax, dy = by - ay, t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy + 1e-9); t = t < 0 ? 0 : t > 1 ? 1 : t; return hypot(x - ax - dx * t, y - ay - dy * t); }
static double sides(const double *v, int n, double x, double y) {
  double best = 1e9; int in = 0;
  for (int i = 0, j = n - 1; i < n; j = i++) { double ax = v[i * 2], ay = v[i * 2 + 1], bx = v[j * 2], by = v[j * 2 + 1], d = away(x, y, ax, ay, bx, by); if (d < best) best = d; if ((ay > y) != (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) in = !in; }
  return in ? -best : best;
}
static double part(char k, const double *v, int n, double x, double y) {
  if (k == 'd') return hypot(x - v[0], y - v[1]) - v[2];
  if (k == 'o') return fabs(hypot(x - v[0], y - v[1]) - v[2]) - v[3] / 2;
  if (k == 'b') { double hx = v[2] / 2, hy = v[3] / 2, qx = fabs(x - v[0] - hx) - hx + v[4], qy = fabs(y - v[1] - hy) - hy + v[4]; return hypot(qx > 0 ? qx : 0, qy > 0 ? qy : 0) + fmin(fmax(qx, qy), 0) - v[4]; }
  if (k == 'c') { double dx = v[3] - v[0], dy = v[4] - v[1], l = hypot(dx, dy), nx = -dy / l / 2, ny = dx / l / 2; double q[8] = {v[0] + nx * v[2], v[1] + ny * v[2], v[3] + nx * v[5], v[4] + ny * v[5], v[3] - nx * v[5], v[4] - ny * v[5], v[0] - nx * v[2], v[1] - ny * v[2]}; return sides(q, 4, x, y); }
  if (k == 'a') {
    double t = atan2(x - v[0], v[1] - y) * 57.29577951, m = (v[3] + v[4]) / 2, h = (v[4] - v[3]) / 2, o = fmod(t - m + 540 + 720, 360) - 180, d = fabs(hypot(x - v[0], y - v[1]) - v[2]) - v[5] / 2;
    if (fabs(o) <= h) return d; double e = (o > 0 ? v[4] : v[3]) / 57.29577951, c = sin(e), s = -cos(e); return away(x, y, v[0] + c * (v[2] - v[5] / 2), v[1] + s * (v[2] - v[5] / 2), v[0] + c * (v[2] + v[5] / 2), v[1] + s * (v[2] + v[5] / 2));
  }
  return sides(v, n / 2, x, y);
}
static int signs(const char *path, int em, int spread) {
  FILE *f = fopen(path, "r"); if (!f) return -1; char l[2000]; int n = 0;
  while (fgets(l, sizeof l, f)) {
    if (l[0] == '#' || l[0] < 33) continue;
    char k[64]; int less[64], c = 0, m[64]; static double v[64][80]; char *s = strtok(l, " \t\n"); fprintf(stderr, "%s ", s);
    while ((s = strtok(NULL, " \t\n"))) { char *z = s + (*s == '-'); if (*z >= 'a' && *z <= 'z') { less[c] = z != s; k[c] = *z; m[c++] = 0; } else v[c - 1][m[c - 1]++] = atof(s); }
    G *q = &g[gn++]; q->font = 2; q->code = 33 + n++; q->adv = 10000; q->w = q->h = em + spread * 2; q->left = -spread * 10000 / em; q->top = 10000 + spread * 10000 / em; q->px = malloc(q->w * q->h);
    for (int y = 0; y < q->h; y++) for (int x = 0; x < q->w; x++) {
      double px = (x + .5 - spread) * 24 / em, py = (y + .5 - spread) * 24 / em, d = 1e9;
      for (int i = 0; i < c; i++) { double e = part(k[i], v[i], m[i], px, py); d = less[i] ? fmax(d, -e) : fmin(d, e); }
      double t = 127.5 - d * em / 24 / spread * 127.5; q->px[y * q->w + x] = (uint8_t)(t < 0 ? 0 : t > 255 ? 255 : t + .5);
    }
  }
  fclose(f); fprintf(stderr, "\n%d icons\n", n); return n;
}
// The wordmark: one large glyph, code 1 of the icons' face, with a field deep enough to bevel its edges.
static int word(const char *path, double k, int spread) {
  FILE *f = fopen(path, "r"); if (!f) return -1; char l[2000]; double W0 = 0, H0 = 0, at = 0; static double v[64][80]; static int m[64]; char kind[64]; int less[64], c = 0;
  while (fgets(l, sizeof l, f)) {
    if (l[0] == '#' || l[0] < 33) continue; if (!strncmp(l, "word", 4)) { sscanf(l, "word %lf %lf", &W0, &H0); continue; }
    char *s = strtok(l, " \t\n"); at = atof(s + 1);
    while ((s = strtok(NULL, " \t\n"))) { char *z = s + (*s == '-'); if (*z >= 'a' && *z <= 'z') { less[c] = z != s; kind[c] = *z; m[c++] = 0; } else { double q = atof(s); v[c - 1][m[c - 1]] = q + (m[c - 1] % 2 ? 0 : at); m[c - 1]++; } }
  }
  fclose(f); G *q = &g[gn++]; q->font = 2; q->code = 1; q->w = (int)(W0 * k) + spread * 2; q->h = (int)(H0 * k) + spread * 2; q->adv = (int)(W0 * 100 / H0 * 100); q->left = q->top = 0; q->px = malloc(q->w * q->h);
  for (int y = 0; y < q->h; y++) for (int x = 0; x < q->w; x++) {
    double px = (x + .5 - spread) / k, py = (y + .5 - spread) / k, d = 1e9, e;
    for (int i = 0; i < c; i++) { e = part(kind[i], v[i], m[i], px, py); d = less[i] ? fmax(d, -e) : fmin(d, e); }
    double t = 127.5 - d * k / spread * 127.5; q->px[y * q->w + x] = (uint8_t)(t < 0 ? 0 : t > 255 ? 255 : t + .5);
  }
  return 0;
}
static int taller(const void *a, const void *b) { const G *p = a, *q = b; return q->h - p->h ? q->h - p->h : p->code - q->code; }
int main(int n, char **v) {
  if (n < 8) return fprintf(stderr, "maketype TEXT.ttf AXES DISPLAY.ttf AXES SIGNS.txt WORDMARK.txt OUT.c\n"), 1;
  FT_Library lib; FT_Init_FreeType(&lib); FT_Face f[2]; int em[2] = {42, 72}, spread[2] = {5, 5}, m[2][4], kn = 0; uint8_t *kern = malloc(4 * 95 * 95 * 2);
  int extra[] = {0x2013, 0x2014, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2026, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212, 0x2713, 0x221e};
  for (int k = 0; k < 2; k++) {
    if (FT_New_Face(lib, v[1 + k * 2], 0, &f[k])) return fprintf(stderr, "cannot read %s\n", v[1 + k * 2]), 1;
    settle(lib, f[k], v[2 + k * 2]);
    for (int c = 32; c < 127; c++) add(f[k], k, c, em[k], spread[k]);
    for (int c = 0xa1; c < 0x180; c++) add(f[k], k, c, em[k], spread[k]);
    if (!k) for (int c = 0x400; c < 0x460; c++) add(f[k], k, c, em[k], spread[k]);
    for (int i = 0; i < 15; i++) add(f[k], k, extra[i], em[k], spread[k]);
    double u = f[k]->units_per_EM; FT_Load_Char(f[k], 'H', FT_LOAD_NO_SCALE); m[k][0] = (int)(f[k]->glyph->metrics.horiBearingY / u * 10000);
    FT_Load_Char(f[k], 'x', FT_LOAD_NO_SCALE); m[k][1] = (int)(f[k]->glyph->metrics.horiBearingY / u * 10000); m[k][2] = em[k]; m[k][3] = spread[k];
    FT_Set_Pixel_Sizes(f[k], 0, 1000); hb_font_t *h = hb_ft_font_create(f[k], NULL); hb_feature_t off[2]; hb_feature_from_string("-liga", -1, off); hb_feature_from_string("-calt", -1, off + 1);
    for (int a = 33; a < 127; a++) for (int b = 33; b < 127; b++) {
      char s[2] = {a, b}; int adv = 0; hb_buffer_t *z = hb_buffer_create(); hb_buffer_add_utf8(z, s, 2, 0, 2); hb_buffer_guess_segment_properties(z); hb_shape(h, z, off, 2);
      unsigned c; hb_glyph_position_t *p = hb_buffer_get_glyph_positions(z, &c); if (c == 2) { adv = p[0].x_advance; FT_Load_Char(f[k], a, FT_LOAD_NO_HINTING); int d = (int)lround((adv - f[k]->glyph->advance.x) / 64.0);
        if (abs(d) >= 8) { uint8_t *o = kern + kn++ * 4; o[0] = k; o[1] = a; o[2] = b; o[3] = (uint8_t)(int8_t)(d < -127 ? -127 : d > 127 ? 127 : d); } }
      hb_buffer_destroy(z);
    }
  }
  if (signs(v[5], 56, 5) < 0) return fprintf(stderr, "cannot read %s\n", v[5]), 1;
  if (word(v[6], 1.7, 14) < 0) return fprintf(stderr, "cannot read %s\n", v[6]), 1;
  qsort(g, gn, sizeof *g, taller); int x = 1, y = 1, row = 0;
  for (int i = 0; i < gn; i++) { G *q = &g[i]; if (!q->w) continue; if (x + q->w + 1 > W) { x = 1; y += row + 1; row = 0; } if (y + q->h + 1 > MAXH) return fprintf(stderr, "atlas full\n"), 1;
    q->x = x; q->y = y; for (int r = 0; r < q->h; r++) memcpy(atlas + (y + r) * W + x, q->px + r * q->w, q->w); x += q->w + 1; if (q->h > row) row = q->h; }
  int H = (y + row + 4) / 4 * 4;
  u16(gn); u16(kn); u16(W); u16(H); for (int k = 0; k < 2; k++) for (int i = 0; i < 4; i++) u16(m[k][i]);
  for (int i = 0; i < gn; i++) { G *q = &g[i]; u8(q->font); u8(0); u16(q->code); u16(q->adv); u16(q->left); u16(q->top); u16(q->x); u16(q->y); u16(q->w); u16(q->h); }
  put(kern, kn * 4); for (int r = 0; r < H; r++) { uint8_t was = 0; for (int c = 0; c < W; c++) { uint8_t p = atlas[r * W + c]; u8(p - was); was = p; } }
  uLongf zn = compressBound(on) + 64; uint8_t *z = malloc(zn); z_stream s = {0}; deflateInit2(&s, 9, Z_DEFLATED, 31, 9, Z_DEFAULT_STRATEGY); s.next_in = out; s.avail_in = on; s.next_out = z; s.avail_out = zn; deflate(&s, Z_FINISH); size_t zl = s.total_out;
  FILE *o = fopen(v[7], "w"); fprintf(o, "// Made by tools/type/make.c from Commissioner and Grenze, both under the SIL Open\n// Font License 1.1; this altered form is under it too. See docs/TYPE.md. Do not edit.\n#include <stddef.h>\n#include <stdint.h>\n#include <string.h>\nstatic const char text[] =\n");
  static const char d[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; int col = 0; size_t i = 0, real = zl; while (zl % 3) z[zl++] = 0;
  for (; i < zl; i += 3) { if (!col) fputc('"', o); uint32_t t = z[i] << 16 | z[i + 1] << 8 | z[i + 2]; for (int k = 18; k >= 0; k -= 6) fputc(d[t >> k & 63], o); if (++col == 48 || i + 3 >= zl) { fputs("\"\n", o); col = 0; } }
  fprintf(o, ";\nint32_t hf_type(uint8_t *o, size_t n) {\n  static const char d[] = \"%s\"; uint8_t r[256] = {0}; for (int i = 0; i < 64; i++) r[(uint8_t)d[i]] = (uint8_t)i;\n  size_t k = (sizeof text - 1) / 4 * 3; if (n < k) return (int32_t)k; const uint8_t *t = (const uint8_t *)text;\n  for (size_t i = 0; i < k; i += 3, t += 4) { uint32_t v = (uint32_t)r[t[0]] << 18 | (uint32_t)r[t[1]] << 12 | (uint32_t)r[t[2]] << 6 | r[t[3]]; o[i] = v >> 16; o[i + 1] = v >> 8 & 255; o[i + 2] = v & 255; }\n  return %zu;\n}\n", d, real);
  fclose(o); FILE *p = fopen(".build/atlas.pgm", "wb"); if (p) { fprintf(p, "P5 %d %d 255\n", W, H); fwrite(atlas, W, H, p); fclose(p); }
  printf("%d glyphs, %d kerning pairs, %dx%d, %zu bytes packed\n", gn, kn, W, H, zl); return 0;
}
