// Wet brush on rough paper: colors pool at the edges and run together.
//@ knob BRUSH 5 2 9 size of the brush in pixels
//@ picture
// Averages the calmest of four corners around a point, which leaves flat strokes with crisp borders.
vec3 stroke(vec2 q, float r) {
    vec3 best = vec3(0.0); float low = 1e9; float s = r / 3.0;
    for (int k = 0; k < 4; k++) {
        vec2 g = vec2(k & 1, k >> 1) * 2.0 - 1.0; vec3 a = vec3(0.0), b = vec3(0.0);
        for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++) { vec3 c = raw(q + g * vec2(x, y) * s * screen.zw); c /= 1.0 + c; a += c; b += c * c; }
        a /= 16.0; b = abs(b / 16.0 - a * a); float v = b.r + b.g + b.b; if (v < low) { low = v; best = a; }
    }
    return best;
}
vec3 picture(vec3 c, vec2 q) {
    float k = screen.y / 720.0; vec2 px = q * screen.xy / k; float r = BRUSH * k;
    vec2 run = (texture(noise, px * 0.0030).gb - 0.5) * 9.0 + (texture(noise, px * 0.012).rb - 0.5) * 3.0; vec2 p = q + run * k * screen.zw;
    vec3 s = stroke(p, r); vec2 e = screen.zw * r * 0.9; s = develop(s / max(1.0 - s, 0.02));
    vec3 d = abs(see(p + e) - see(p - e)) * 0.8 + abs(see(p + vec2(e.x, -e.y)) - see(p - vec2(e.x, -e.y))) * 0.8; float rim = 0.5 * smoothstep(0.28, 1.1, d.r + d.g + d.b);
    float g = dot(s, vec3(0.3, 0.6, 0.1)); s = mix(vec3(g), s, 1.35); s = pow(clamp(s, 0.0, 1.0), vec3(0.72));
    float paper = texture(noise, px * 0.0085).b * 0.6 + texture(noise, px * 0.031).b * 0.4, pool = texture(noise, px * 0.0014).r;
    s = 1.0 - (1.0 - s) * (0.62 + 0.55 * pool) * (0.86 + 0.28 * paper); s *= 1.0 - rim * 0.65;
    // The page shows at the border, where the brush didn't reach.
    vec2 m = min(q, 1.0 - q) * vec2(screen.x / screen.y, 1.0); float bare = smoothstep(0.015, 0.060, min(m.x, m.y) + (texture(noise, px * 0.004).r - 0.5) * 0.07 + (paper - 0.5) * 0.02);
    return mix(vec3(0.975, 0.960, 0.925) * (0.95 + 0.07 * paper), clamp(s, 0.0, 1.0) * vec3(1.0, 0.99, 0.965), bare);
}
