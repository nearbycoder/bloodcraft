// The game's way of putting pictures, light and film on blocks (game/surface_shader.blood, light_shaders.blood,
// shape_shader.blood, post_shaders.blood), cut down to what one small piece of land needs, for WebGL 2.
const HEAD = `#version 300 es
precision highp float; precision highp int; precision highp sampler2DArray; precision highp sampler2DShadow;
`;
const FACES = `
const vec3 FU[7] = vec3[](vec3(1,0,0), vec3(1,0,0), vec3(0,0,-1), vec3(0,0,1), vec3(1,0,0), vec3(-1,0,0), vec3(1,0,0));
const vec3 FV[7] = vec3[](vec3(0,0,1), vec3(0,0,-1), vec3(0,-1,0), vec3(0,-1,0), vec3(0,-1,0), vec3(0,-1,0), vec3(0,-1,0));
const vec3 FN[7] = vec3[](vec3(0,1,0), vec3(0,-1,0), vec3(1,0,0), vec3(-1,0,0), vec3(0,0,1), vec3(0,0,-1), vec3(0,1,0));
const float D = 0.70710678;
const vec3 LEAN[8] = vec3[](vec3(0,D,D), vec3(-D,D,0), vec3(0,D,-D), vec3(D,D,0), vec3(0,-D,D), vec3(-D,-D,0), vec3(0,-D,-D), vec3(D,-D,0));
const uint LIKE[4] = uint[](4u, 3u, 5u, 2u);
uint like(uint f) { return f > 7u ? LIKE[f & 3u] : f; }
vec3 facing(uint f) { return f > 7u ? LEAN[f - 8u] : FN[f]; }
`;
// `kind`: 0 cubes and plants, 1 liquid, 2 shaped blocks.
export const LAND_VS = HEAD + FACES + `
layout(location=0) in uvec2 a; uniform vec3 origin; uniform vec3 home; uniform mat4 vp; uniform int kind; uniform vec4 grow; uniform vec4 pop; uniform vec2 span;
out vec3 world; out vec3 at_b; out vec2 uv; flat out uint word; flat out uint face; flat out uint run; out float ao; out vec2 lit; flat out float born;
const vec2 C[4] = vec2[](vec2(0,1), vec2(1,1), vec2(1,0), vec2(0,0));
float chance(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
void main() {
  vec3 l, mid;
  if (kind == 2) {
    l = vec3(float(a.x & 511u), float((a.x >> 9) & 4095u), float((a.x >> 21) & 511u)) / 16.0;
    word = a.y & 16383u; face = (a.y >> 14) & 15u; run = 0u; ao = float((a.y >> 18) & 15u) / 15.0; lit = vec2(float((a.y >> 22) & 31u), float((a.y >> 27) & 31u)) / 30.0;
    uint s = like(face); vec3 p = l + home; uv = vec2(dot(l, FU[s]), dot(l, FV[s])); at_b = p; if ((a.x >> 31) == 1u) { uv = uv.yx; run = 15u; }
    mid = l;
  } else {
    l = vec3(float(a.x & 31u), float((a.x >> 5) & 255u), float((a.x >> 13) & 31u)); at_b = l + home;
    face = (a.x >> 18) & 7u; ao = float((a.x >> 21) & 3u) / 3.0; uv = C[(a.x >> 23) & 3u];
    word = (a.y & 1023u) | ((a.x >> 27) << 10); run = a.y >> 28; lit = vec2(float((a.y >> 10) & 63u), float((a.y >> 16) & 63u)) / 60.0;
    mid = face == 6u ? vec3(l.x, l.y - (1.0 - uv.y), l.z) : l - FU[face] * (uv.x - 0.5) - FV[face] * (uv.y - 0.5) - FN[face] * 0.5;
    if (kind == 1) l.y -= float((a.y >> 22) & 63u) / 32.0 + (face == 0u ? 0.04 : 0.0);
  }
  vec3 m = mid + origin;
  // A block comes when its turn has come: from the foot up, from the middle out, each a little off the beat.
  float turn = 0.50 * clamp((m.y - span.x) / (span.y - span.x), 0.0, 1.0) + 0.24 * length(m.xz) / 38.0 + 0.10 * chance(floor(m) + 7.0) + (face == 6u ? 0.10 : 0.0);
  float t = clamp((grow.x - turn) / 0.16, 0.0, 1.0), s = grow.y > 0.5 ? t * t * (3.0 - 2.0 * t) : 1.0 + 2.2 * pow(t - 1.0, 3.0) + 1.2 * pow(t - 1.0, 2.0);
  born = grow.x >= 1.0 ? 0.0 : (1.0 - t) * step(0.001, t);
  if (grow.x < 1.0) l = mid + (l - mid) * max(s, 0.0) - vec3(0.0, (1.0 - t) * (1.0 - t) * 5.0, 0.0);
  // What was just put down swells into place.
  if (pop.w > 0.0 && kind != 1) { vec3 d = abs((kind == 2 ? l + origin : m) - pop.xyz); if (max(d.x, max(d.y, d.z)) < (kind == 2 ? 0.51 : 0.02)) l += (pop.xyz - origin - l) * pop.w; }
  world = l + origin; gl_Position = t <= 0.0 && grow.x < 1.0 ? vec4(2.0, 2.0, 2.0, 1.0) : vp * vec4(world, 1.0);
}`;
export const DEPTH_FS = HEAD + `
in vec2 uv; flat in uint word; uniform sampler2DArray atlas; void main() { if (texture(atlas, vec3(uv, float(word & 1023u))).a < 0.25) discard; }`;
const LIGHT = `
uniform sampler2DShadow shadow; uniform mat4 to_sun; uniform vec3 eye, sun, key, up_l, side_l, down_l, glow_l, star; uniform vec2 film_k;
float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float ign(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
float caught = 0.0;
float sunlit(vec3 r, vec3 n) {
  float nl = max(dot(n, sun), 0.05); vec3 s = (to_sun * vec4(r + n * 0.05 * (0.8 + 1.6 * (1.0 - nl)), 1.0)).xyz * 0.5 + 0.5;
  float a = ign(gl_FragCoord.xy) * 6.2831853, t = 0.0; vec2 q = vec2(cos(a), sin(a)) / vec2(textureSize(shadow, 0)) * 1.5; s.z -= 0.0011;
  for (int j = 0; j < 4; j++) { t += texture(shadow, vec3(s.xy + q * (j < 2 ? 1.0 : 0.45), s.z)); q = vec2(-q.y, q.x) * (j == 1 ? vec2(0.7, 1.2) : vec2(1.0)); }
  return t * 0.25;
}
vec3 ambient(vec3 n) { vec3 wall = side_l + glow_l * clamp(dot(n.xz, normalize(star.xz)) * 0.6 + 0.4, 0.0, 1.0); return n.y >= 0.0 ? mix(wall, up_l, n.y) : mix(wall, down_l, -n.y); }
vec3 sky(vec3 d) { return mix(side_l * 1.5 + glow_l * max(dot(d, star), 0.0), up_l * 1.1, sqrt(clamp(d.y, 0.0, 1.0))); }
vec3 light_on(vec3 n, vec3 g, vec2 lit, float ao, vec3 world) {
  float nl = max(dot(n, sun), 0.0) * smoothstep(0.0, 0.06, dot(g, sun)); caught = 0.0; vec3 sunny = vec3(0.0);
  if (nl > 0.0) { caught = sunlit(world, g); sunny = key * nl * caught; }
  float open = lit.x * (0.25 + 0.75 * lit.x), l = lit.y, corner = mix(0.42, 1.0, ao);
  vec3 lamp = vec3(1.55, 0.82, 0.38) * (l * l * (l * 1.15 + 0.28) + l * 0.05);
  return ((ambient(n)) * max(open, 0.24) + vec3(0.0050, 0.0042, 0.0062)) * corner + lamp * mix(0.6, 1.0, ao) + sunny * mix(0.78, 1.0, ao);
}
vec3 film(vec3 c) {
  c *= film_k.x; float l0 = lum(c), dim = (1.0 - smoothstep(0.004, 0.16, l0)) * film_k.y; c = mix(c, lum(c * vec3(0.55, 1.0, 1.9)) * vec3(0.62, 0.86, 1.28), dim * 0.6);
  c = mat3(0.842479, 0.042328, 0.042376, 0.078434, 0.878469, 0.078434, 0.079224, 0.079166, 0.879143) * c;
  c = clamp((log2(max(c, 1e-7)) + 11.6) / 15.4, 0.0, 1.0); vec3 a = c * c, b = a * a;
  c = 15.5 * b * a - 40.14 * b * c + 31.96 * b - 6.868 * a * c + 0.4298 * a + 0.1191 * c - 0.00232;
  c = pow(max(c, 0.0), vec3(1.22)); c = max(mix(vec3(lum(c)), c, 1.24), 0.0);
  return clamp(mat3(1.196879, -0.052897, -0.052972, -0.098021, 1.151903, -0.098043, -0.099030, -0.098961, 1.151074) * c, 0.0, 1.0);
}`;
const SURFACE = `
uniform sampler2DArray atlas, relief; uniform uint hosts[15];
struct Surface { vec3 c; float a; float glow; vec3 n; float rough; };
float chance(ivec3 p) { uvec3 v = uvec3(p & 255) * uvec3(1597334677u, 3812015801u, 2798796415u); uint h = (v.x ^ v.y ^ v.z) * 1597334677u; h ^= h >> 15u; h *= 2246822519u; return float((h ^ (h >> 13u)) >> 8u) / 16777216.0; }
float swell(vec2 p, int k) { vec2 i = floor(p), f = p - i; f = f * f * (3.0 - 2.0 * f); ivec2 c = ivec2(i); return mix(mix(chance(ivec3(c, k)), chance(ivec3(c + ivec2(1, 0), k)), f.x), mix(chance(ivec3(c + ivec2(0, 1), k)), chance(ivec3(c + ivec2(1, 1), k)), f.x), f.y); }
Surface surface(uint word, uint face, vec2 uv, vec3 at) {
  Surface s; uint how = (word >> 10u) & 7u; if (how == 6u) how = 0u; float l = float(word & 1023u); vec4 c, m; vec3 N = FN[face], U = FU[face], V = FV[face];
  vec2 w = vec2(dot(at, U), dot(at, V)), wx = dFdx(w), wy = dFdy(w), ux = dFdx(uv), uy = dFdy(uv); int plane = int(floor(dot(at, abs(N)) + 0.5)); float wide = swell(w * 0.23 + 7.0, plane + 40);
  if (how == 4u) { ivec3 b = ivec3(floor(at - N * 0.5)); vec2 o = vec2(chance(b), chance(b.zxy + 9)); c = textureGrad(atlas, vec3(uv + o, l), ux, uy); m = textureGrad(relief, vec3(uv + o, l), ux, uy); }
  else if (how == 3u) {
    uint k = uint(chance(ivec3(floor(at - N * 0.5))) * 8.0); vec2 q = uv - 0.5; if ((k & 1u) == 1u) q.x = -q.x; if ((k & 2u) == 2u) q.y = -q.y; if ((k & 4u) == 4u) q = q.yx;
    vec4 d = vec4(ux, uy); if ((k & 4u) == 4u) d = d.yxwz; c = textureGrad(atlas, vec3(q + 0.5, l), d.xy, d.zw); m = textureGrad(relief, vec3(q + 0.5, l), d.xy, d.zw);
    vec2 b = m.xy * 2.0 - 1.0; if ((k & 4u) == 4u) b = b.yx; if ((k & 1u) == 1u) b.x = -b.x; if ((k & 2u) == 2u) b.y = -b.y; m.xy = b * 0.5 + 0.5;
  }
  else if (how == 0u || how == 7u) { c = textureGrad(atlas, vec3(uv, l), ux, uy); m = textureGrad(relief, vec3(uv, l), ux, uy); }
  else {
    // Two copies of the picture, each slid somewhere at random, trading places in soft patches.
    float k = swell(w * (how == 2u ? vec2(0.80, 0.0) : vec2(0.80)), plane) * 7.0, i = floor(k), f = k - i;
    vec2 a = vec2(chance(ivec3(int(i), 3, 1)), chance(ivec3(int(i), 7, 2))), b = vec2(chance(ivec3(int(i) + 1, 3, 1)), chance(ivec3(int(i) + 1, 7, 2))); if (how == 2u) { a.y = 0.0; b.y = 0.0; }
    vec4 c1 = textureGrad(atlas, vec3(w + a, l), wx, wy), c2 = textureGrad(atlas, vec3(w + b, l), wx, wy); float t = smoothstep(0.30, 0.70, f - 0.35 * dot(c1.rgb - c2.rgb, vec3(1.0))); c = mix(c1, c2, t);
    m = mix(textureGrad(relief, vec3(w + a, l), wx, wy), textureGrad(relief, vec3(w + b, l), wx, wy), t);
  }
  s.c = c.rgb * (0.86 + 0.28 * wide); s.a = how == 5u ? 0.5 : min(c.a * 2.0, 1.0); s.glow = clamp(c.a * 2.0 - 1.08, 0.0, 1.0); s.rough = m.z; vec2 t = m.xy * 2.0 - 1.0; bool worked = how == 0u || how > 2u;
  if (face < 6u && how != 7u) { vec2 e = (fract(uv) - 0.5) * 2.0, r = smoothstep(vec2(0.93), vec2(1.0), abs(e)) * sign(e) * clamp(1.4 - max(fwidth(uv.x), fwidth(uv.y)) * 10.0, 0.0, 1.0); t += r * (worked ? 0.45 : 0.16); s.c *= 1.0 - (worked ? 0.16 : 0.10) * max(abs(r.x), abs(r.y)); }
  s.n = face == 6u ? normalize(vec3(0.0, 1.0, 0.0) + (U * t.x + vec3(0, 0, 1) * t.y) * 0.5) : normalize(U * t.x + V * t.y + N * sqrt(max(1.0 - dot(t, t), 0.05)));
  return s;
}
void lay_in(inout Surface t, uint word, uint host, uint face, vec2 uv, vec3 at) {
  if (((word >> 10u) & 7u) != 6u) return; Surface q = surface(hosts[host], face, uv, at);
  float k = smoothstep(0.50, 0.76, t.rough), rim = smoothstep(0.86, 0.95, t.rough); t.c = mix(t.c, q.c * (0.86 - 0.66 * rim), k); t.n = normalize(mix(t.n, q.n, k * (1.0 - 0.5 * rim))); t.rough = mix(t.rough, q.rough, k); t.glow = mix(t.glow, q.glow, k);
}`;
const IN = `in vec3 world; in vec3 at_b; in vec2 uv; flat in uint word; flat in uint face; flat in uint run; in float ao; in vec2 lit; flat in float born; uniform float seen; out vec4 o;`;
export const LAND_FS = HEAD + FACES + LIGHT + SURFACE + IN + `
void main() {
  uint k = like(face); Surface t = surface(word, k, uv, at_b); if (run > 0u && run < 15u && face < 6u) lay_in(t, word, run, face, uv, at_b);
  if (t.a < 0.5) discard; vec3 n = facing(face), v = normalize(eye - world); if (face > 7u) t.n = n;
  vec3 l = light_on(t.n, n, lit, ao, world), col = t.c * l + t.c * t.glow * 2.0;
  float g = 1.0 - t.rough; if (g > 0.12 && face != 6u) { vec3 h = normalize(v + sun); float p = exp2(1.0 + g * g * 10.0); col += min(key * caught * pow(max(dot(t.n, h), 0.0), p) * (p + 8.0) * 0.030, vec3(6.0)) * 0.05 + sky(reflect(-v, t.n)) * lit.x * lit.x * pow(1.0 - max(dot(v, t.n), 0.0), 5.0) * g; }
  col += vec3(1.0, 0.55, 0.25) * born * 0.25 / film_k.x; o = vec4(film(col) * seen, seen);
}`;
export const LIQUID_FS = HEAD + FACES + LIGHT + SURFACE + IN + `
void main() {
  vec3 v = normalize(eye - world), n = FN[face];
  if (run == 15u) { Surface t = surface(word, face, uv, at_b); float thick = t.a * 2.0; if (t.a >= 0.5 || thick < 0.02) discard; vec3 l = light_on(t.n, n, lit, ao, world); float a = thick * 0.55 + 0.05; o = vec4(film(t.c * l + sky(reflect(-v, n)) * 0.12) * a, a) * seen; return; }
  bool clear = ((word >> 10u) & 7u) == 5u; if (dot(v, n) < 0.0) n = -n; vec3 flat_n = n;
  if (face == 0u) { vec2 p = at_b.xz; n = normalize(vec3(0.05 * sin(p.x * 1.7 + 1.3 * sin(p.y * 0.9)) + 0.035 * sin(p.x * 3.1 - p.y * 2.3), 1.0, 0.05 * cos(p.y * 1.9 + 1.1 * sin(p.x * 1.1)) + 0.03 * sin(p.y * 4.1 + p.x * 1.7))); }
  vec3 tone = textureLod(atlas, vec3(0.5, 0.5, float(word & 1023u)), 5.0).rgb; Surface t = surface(word, face, uv, at_b); vec3 l = light_on(flat_n, flat_n, lit, 1.0, world);
  float fr = 0.03 + 0.97 * pow(1.0 - clamp(dot(v, n), 0.0, 1.0), 5.0); vec3 k = reflect(-v, n); k.y = abs(k.y);
  vec3 body = clear ? tone * (l * 0.75 + 0.04) + t.c * l * 0.15 : tone * (l * 0.55 + 0.055) + t.c * t.c * (0.45 + 0.35 * lum(l)) + t.c * t.glow;
  vec3 shine = sky(k) * lit.x + key * caught * pow(max(dot(normalize(k), sun), 0.0), 240.0) * 9.0; float a = clear ? mix(0.80, 1.0, fr) : 1.0;
  o = vec4(film(mix(body, shine, fr)) * a, a) * seen;
}`;
// Lines around the block one points at, and the crumbs of a broken one.
export const BIT_VS = HEAD + `
layout(location=0) in vec3 p; layout(location=1) in vec4 at; layout(location=2) in vec4 tint; uniform mat4 vp; uniform vec2 turn; out vec4 c; out vec3 w;
void main() { vec3 q = p * at.w; float a = tint.w * 9.0 * turn.x, s = sin(a), k = cos(a); q = vec3(q.x * k - q.z * s, q.y, q.x * s + q.z * k); w = p; c = tint; gl_Position = vp * vec4(at.xyz + q, 1.0); }`;
export const BIT_FS = HEAD + LIGHT + `in vec4 c; in vec3 w; uniform float plain; out vec4 o;
void main() { if (plain > 0.0) { o = vec4(c.rgb * plain, plain); return; } vec3 n = normalize(cross(dFdx(w), dFdy(w))); o = vec4(film(c.rgb * (up_l + key * 0.45 + vec3(0.01)) * (0.8 + 0.3 * n.y)), 1.0); }`;
export const SCREEN_VS = HEAD + `out vec2 q; void main() { q = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(q * 2.0 - 1.0, 0.0, 1.0); }`;
// Takes one picture out of a sheet: color on the left, relief in the middle, holes and glow on the right.
export const LAY_FS = HEAD + `in vec2 q; uniform sampler2D sheet; uniform vec2 at; uniform float px; layout(location=0) out vec4 c; layout(location=1) out vec4 r;
vec4 get(float k) { return texelFetch(sheet, ivec2(at * px + vec2(k * 8.0 * px, 0.0) + floor(gl_FragCoord.xy)), 0); }
void main() { vec3 a = get(0.0).rgb; c = vec4(mix(a / 12.92, pow((a + 0.055) / 1.055, vec3(2.4)), step(0.04045, a)), get(2.0).g); r = vec4(get(1.0).rgb, 1.0); }`;
