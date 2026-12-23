// A handheld from another life: fat pixels, sixteen colors, ordered dots.
//@ knob TALL 216 60 540 rows of pixels
//@ knob DITHER 0.9 0 2 how much the dots mix
//@ picture
const vec3 P[16] = vec3[](vec3(0.075,0.055,0.110), vec3(0.200,0.110,0.200), vec3(0.380,0.140,0.215), vec3(0.690,0.120,0.235), vec3(0.930,0.330,0.330), vec3(0.955,0.690,0.390), vec3(0.985,0.905,0.690), vec3(0.560,0.700,0.330),
    vec3(0.230,0.480,0.290), vec3(0.110,0.270,0.270), vec3(0.150,0.215,0.420), vec3(0.260,0.410,0.690), vec3(0.440,0.690,0.840), vec3(0.760,0.880,0.900), vec3(0.560,0.500,0.540), vec3(0.350,0.300,0.360));
vec3 picture(vec3 c, vec2 q) {
    vec2 n = vec2(floor(TALL * screen.x / screen.y), TALL), i = floor(q * n), p = (i + 0.5) / n, h = 0.25 / n;
    vec3 s = (see(p + h) + see(p - h) + see(p + vec2(h.x, -h.y)) + see(p + vec2(-h.x, h.y))) * 0.25;
    // Outline what stands in front, one fat pixel wide.
    float z = far(p), edge = 0.0; for (int k = 0; k < 4; k++) { vec2 o = k == 0 ? vec2(1.0, 0.0) : k == 1 ? vec2(-1.0, 0.0) : k == 2 ? vec2(0.0, 1.0) : vec2(0.0, -1.0); edge = max(edge, step(0.16, (z - far(p + o / n)) / z)); }
    s *= 1.0 - edge * 0.45 * step(z, 150.0); s = clamp((s - 0.5) * 1.18 + 0.53, 0.0, 1.0);
    ivec2 b = ivec2(i) & 3; float M[16] = float[](0., 8., 2., 10., 12., 4., 14., 6., 3., 11., 1., 9., 15., 7., 13., 5.); float t = (M[b.y * 4 + b.x] + 0.5) / 16.0;
    // The two nearest colors, and dots in proportion between them.
    float d1 = 9.0, d2 = 9.0; int a = 0, e = 0; for (int k = 0; k < 16; k++) { vec3 v = (P[k] - s) * vec3(0.9, 1.2, 0.8); float d = dot(v, v); if (d < d1) { d2 = d1; e = a; d1 = d; a = k; } else if (d < d2) { d2 = d; e = k; } }
    d1 = sqrt(d1); d2 = sqrt(d2); return P[d1 / (d1 + d2 + 1e-4) * DITHER > t ? e : a];
}
