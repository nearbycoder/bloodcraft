// Night hunter: everything alive or burning glows, the rest is cold.
//@ exposure 1.0
//@ shafts 0
//@ light
vec3 shade(vec3 lit, vec3 c, vec3 n, vec3 world) {
    vec3 v = normalize(eye.xyz - world); float face_on = abs(dot(v, n)), l = dot(lit, vec3(0.3, 0.6, 0.1));
#ifdef STAGE_BODIES
    return vec3(0.60 + 0.38 * face_on + 0.10 * dot(c, vec3(0.4)));
#elif defined(STAGE_LIQUID)
    return vec3(0.56 + 0.10 * texture(noise, world.xz * 0.06 + clock.x * 0.01).r);
#else
    // Sunlit stone holds a little warmth; hot blocks shine through.
    float warm = 0.10 + 0.16 * (1.0 - exp(-l * 1.1)) + 0.05 * max(n.y, 0.0) + dot(c, vec3(0.3, 0.6, 0.1)) * 0.22; return vec3(warm + smoothstep(1.5, 4.0, max(lit.r, lit.g)) * 0.5);
#endif
}
//@ air
vec3 air_look(vec3 hazed, vec3 bare, vec3 world) { return mix(bare, vec3(0.10), smoothstep(20.0, 200.0, length(world - eye.xyz)) * 0.75); }
//@ sky
vec3 heaven(vec3 c, vec3 d) { return vec3(0.035 + 0.05 * (1.0 - clamp(d.y, 0.0, 1.0)) + smoothstep(0.9985, 0.9992, dot(d, star.xyz)) * 0.9); }
//@ picture
vec3 heat(float t) { vec3 a = vec3(0.01, 0.0, 0.05), b = vec3(0.16, 0.02, 0.42), c = vec3(0.72, 0.08, 0.42), d = vec3(0.99, 0.48, 0.08), e = vec3(1.0, 0.92, 0.35), f = vec3(1.0, 1.0, 0.95); t = clamp(t, 0.0, 1.0) * 5.0; return t < 1.0 ? mix(a, b, t) : t < 2.0 ? mix(b, c, t - 1.0) : t < 3.0 ? mix(c, d, t - 2.0) : t < 4.0 ? mix(d, e, t - 3.0) : mix(e, f, t - 4.0); }
vec3 picture(vec3 c, vec2 q) {
    // The sensor is coarser than the screen, and a little noisy.
    vec2 n = floor(screen.xy / max(screen.y / 480.0, 1.0)), p = (floor(q * n) + 0.5) / n; float t = 0.0; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) t += texture(scene, p + vec2(x, y) * 1.1 / n).r * (x == 0 && y == 0 ? 0.36 : 0.08);
    t += (fract(sin(dot(floor(q * n), vec2(12.99, 78.23)) + floor(clock.x * 12.0) * 7.1) * 43758.5) - 0.5) * 0.030; vec3 o = heat(t);
    // Aiming marks, and a scale down the side.
    vec2 a = (q - 0.5) * vec2(screen.x / screen.y, 1.0), b = abs(a); float box = max(b.x * 0.62, b.y); if (abs(box - 0.30) < 0.0016 && min(b.x, b.y) > 0.17) o = vec3(0.85, 1.0, 0.9);
    if (q.x > 0.962 && q.x < 0.975 && b.y < 0.25) o = heat(a.y * 2.0 + 0.5); return o;
}
