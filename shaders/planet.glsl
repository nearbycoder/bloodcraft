// The world as a toy you could hold: a small round planet seen through a macro lens.
//@ knob ROUND 120 40 2000 how big the planet is
//@ knob BLUR 1.0 0 2 how shallow the focus is
//@ shafts 0
//@ shape
vec3 shape(vec3 p) {
    // Wraps the flat land around a ball whose center lies under your feet.
    vec2 d = p.xz - eye.xz; float r = length(d), a = r / ROUND, h = p.y - eye.y; if (r < 0.01) return p;
    float R = ROUND + h; return vec3(eye.x, eye.y, eye.z) + vec3(d.x / r * sin(a) * R, cos(a) * R - ROUND, d.y / r * sin(a) * R);
}
//@ air
vec3 air_look(vec3 hazed, vec3 bare, vec3 world) { return mix(bare, hazed, 0.18); }
//@ sky
vec3 heaven(vec3 c, vec3 d) {
    // Thin air, then space, with the light side of the haze hugging the ball.
    float t = smoothstep(-0.45, 0.55, d.y); vec3 s = mix(vec3(0.16, 0.42, 0.70), vec3(0.004, 0.006, 0.022), t) * (0.15 + 0.85 * sun.w);
    vec3 g = floor(d * 150.0); float k = fract(sin(dot(g, vec3(12.99, 78.23, 37.72))) * 43758.5); s += vec3(0.9, 0.95, 1.0) * step(0.9965, k) * smoothstep(-0.1, 0.5, d.y);
    s += vec3(9.0, 7.5, 5.0) * smoothstep(0.9990, 0.9994, dot(d, star.xyz)) + vec3(0.8, 0.6, 0.35) * pow(max(dot(d, star.xyz), 0.0), 60.0); return s;
}
//@ picture
vec3 picture(vec3 c, vec2 q) {
    // Only a band across the middle is sharp.
    float off = max(abs(q.y - 0.42) - 0.13, 0.0) * 2.4, r = off * off * 26.0 * BLUR * screen.y / 720.0; vec3 s = see(q); float w = 1.0;
    if (r > 0.4) for (int i = 1; i < 34; i++) { float a = float(i) * 2.399963, d = sqrt(float(i) / 34.0) * r; vec3 k = see(q + vec2(cos(a), sin(a)) * d * screen.zw); float b = 0.4 + dot(k, k); s += k * b; w += b; }
    s /= w; float g = dot(s, vec3(0.3, 0.6, 0.1)); s = clamp(mix(vec3(g), s, 1.42), 0.0, 1.0); vec2 v = q - 0.5; return clamp(s * s * (3.0 - 2.0 * s) * 0.45 + s * 0.62, 0.0, 1.0) * (1.0 - dot(v, v) * 0.45);
}
