// A world drawn in light: black glass, glowing seams, and a sun with the blinds down.
//@ exposure 1.0
//@ shafts 0
//@ knob GLOW 1.0 0.2 3 brightness of the lines
//@ paint
vec3 paint(vec3 c, vec3 n, vec3 world, vec2 uv) { return c * 0.05 + vec3(0.004, 0.002, 0.010); }
//@ light
vec3 shade(vec3 lit, vec3 c, vec3 n, vec3 world) {
#ifdef STAGE_BLOCKS
    // Block seams, kept one pixel wide far away so they don't shimmer.
    vec3 f = fract(world + 0.0005), e = min(f, 1.0 - f) + abs(n) * 9.0; float d = min(e.x, min(e.y, e.z)), w = max(fwidth(d), 0.010);
    float line = smoothstep(w * 1.6 + 0.018, w * 0.4, d) * min(1.0, 0.045 / w + 0.05), halo = exp(-d * 9.0) * 0.10;
    float h = fract(world.y * 0.022 + 0.1); vec3 hue = mix(vec3(0.05, 0.85, 1.6), vec3(1.7, 0.08, 0.95), smoothstep(0.1, 0.9, abs(h * 2.0 - 1.0)));
    if (n.y < 0.5) hue = mix(hue, vec3(0.55, 0.12, 1.7), 0.55);
    float wave = 0.65 + 0.35 * sin(length(world.xz - eye.xz) * 0.35 - clock.x * 2.2);
    return lit * 0.25 + hue * (line * 1.5 + halo) * GLOW * wave + max(lit - 1.0, 0.0) * 0.5;
#elif defined(STAGE_BODIES)
    vec3 v = normalize(eye.xyz - world); float rim = pow(1.0 - abs(dot(v, n)), 1.5); return c * 9.0 * vec3(1.2, 0.7, 0.2) + vec3(1.8, 0.75, 0.10) * (0.12 + rim) * GLOW;
#else
    // Liquid: slow contour lines crossing a dark mirror.
    float f = texture(noise, world.xz * 0.011 + clock.x * 0.004).r * 9.0, r = abs(fract(f) - 0.5) / max(fwidth(f), 0.004); return sky(reflect(normalize(world - eye.xyz), vec3(0.0, 1.0, 0.0))) * 0.35 + vec3(0.05, 0.85, 1.5) * smoothstep(1.8, 0.4, r) * 0.9 * GLOW;
#endif
}
//@ air
vec3 air_look(vec3 hazed, vec3 bare, vec3 world) { float r = length(world - eye.xyz); return mix(bare, vec3(0.10, 0.010, 0.13), smoothstep(0.15, 0.95, r / fog.x)); }
//@ sky
vec3 heaven(vec3 c, vec3 d) {
    float up = clamp(d.y, 0.0, 1.0); vec3 s = mix(vec3(0.42, 0.025, 0.30), vec3(0.006, 0.004, 0.035), pow(up, 0.38));
    vec3 at = normalize(vec3(star.x, 0.0, star.z) + vec3(1e-4)); at = normalize(vec3(at.x, 0.16, at.z)); float a = acos(clamp(dot(d, at), -1.0, 1.0)), y = (d.y - at.y) / 0.24;
    float bars = y > 0.35 ? 1.0 : step(0.10 + 0.42 * (0.35 - y) * 0.6, fract(y * 5.5));
    s += mix(vec3(2.6, 0.12, 0.85), vec3(2.8, 1.7, 0.15), clamp(y * 0.5 + 0.5, 0.0, 1.0)) * smoothstep(0.245, 0.240, a) * bars; s += vec3(0.65, 0.05, 0.40) * exp(-a * 3.2) * 0.35;
    vec3 g = floor(d * 160.0); float k = fract(sin(dot(g, vec3(12.99, 78.23, 37.72))) * 43758.5); s += vec3(0.6, 0.8, 1.0) * step(0.9975, k) * up * 1.4;
    return s;
}
