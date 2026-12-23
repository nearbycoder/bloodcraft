// The game as a green screen would have shown it: letters, scan lines, a curved tube.
//@ knob ROWS 72 24 160 lines of text
//@ knob TINT 0.12 0 1 how much of the real color comes through
//@ picture
// Each letter is 5 by 5 dots packed into a number, from darkest to brightest.
float letter(int k, vec2 p) {
    int G[10] = int[](0, 4194304, 131200, 14336, 145536, 332772, 11512810, 15324974, 15255086, 33061407); ivec2 i = ivec2(floor(p * vec2(6.0, 7.0)) - vec2(0.0, 1.0)); if (i.x < 0 || i.y < 0 || i.x > 4 || i.y > 4) return 0.0;
    return float((G[clamp(k, 0, 9)] >> (i.y * 5 + i.x)) & 1);
}
vec3 picture(vec3 c, vec2 q) {
    vec2 v = q * 2.0 - 1.0; v *= 1.0 + dot(v.yx, v.yx) * vec2(0.022, 0.034); vec2 p = v * 0.5 + 0.5; if (p.x < 0.0 || p.y < 0.0 || p.x > 1.0 || p.y > 1.0) return vec3(0.004, 0.010, 0.006);
    vec2 n = vec2(floor(ROWS * screen.x / screen.y * 1.55), ROWS), i = floor(p * n), m = (i + 0.5) / n, h = 0.3 / n, f = fract(p * n);
    vec3 s = (see(m) + see(m + h) + see(m - h) + see(m + vec2(h.x, -h.y)) + see(m + vec2(-h.x, h.y))) * 0.2; float l = mix(dot(s, vec3(0.3, 0.6, 0.1)), max(s.r, max(s.g, s.b)), 0.65);
    // Edges of things get brighter letters, so shapes survive.
    float z = far(m), e = clamp((abs(far(m + vec2(1.0, 0.0) / n) - z) + abs(far(m + vec2(0.0, 1.0) / n) - z)) / z * 1.6, 0.0, 1.0) * step(z, 300.0); if (z > 600.0) l *= l * 0.45; l = clamp(smoothstep(0.03, 0.85, l) * 0.9 + e * 0.45, 0.0, 1.0);
    float on = letter(int(l * 9.99), f), px = p.y * screen.y; vec3 green = mix(vec3(0.16, 1.0, 0.40), s / max(max(s.r, max(s.g, s.b)), 0.05), TINT);
    vec3 o = green * (on * (0.30 + 0.85 * l) + l * 0.13 + 0.012); o *= 0.84 + 0.16 * sin(px * 3.14159 / max(screen.y / 480.0, 1.0)); o *= 0.97 + 0.03 * sin(clock.x * 70.0); o += green * 0.05 * smoothstep(0.06, 0.0, abs(fract(p.y + clock.x * 0.11) - 0.5));
    return o * (1.12 - dot(v, v) * 0.34);
}
