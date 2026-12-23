// Saturday morning: flat bands of light, bold outlines, candy colors.
//@ knob BANDS 3 2 8 steps of light
//@ knob LINE 1.6 0.5 4 thickness of the outlines in pixels
//@ shafts 0
//@ paint
vec3 paint(vec3 c, vec3 n, vec3 world, vec2 uv) {
    // Calm the texture down so shapes read before detail.
    float l = dot(c, vec3(0.3, 0.6, 0.1)); vec3 h = c / max(l, 0.02); l = mix(l, floor(sqrt(l) * 7.0 + 0.5) * floor(sqrt(l) * 7.0 + 0.5) / 49.0, 0.7);
    return max(mix(vec3(1.0), h, 1.12), 0.0) * l * 1.25;
}
//@ sky
vec3 heaven(vec3 c, vec3 d) {
    float day = clamp(sun.w, 0.0, 1.0), t = floor(clamp(d.y, 0.0, 1.0) * 7.0) / 7.0;
    vec3 s = mix(vec3(0.62, 0.90, 1.0), vec3(0.10, 0.42, 0.95), t) * mix(0.10, 1.0, day);
    vec2 p = d.xz / (d.y + 0.16) * 0.32 + clock.x * 0.0012; float n = texture(noise, p * 0.55).r * 0.7 + texture(noise, p * 1.6).r * 0.3;
    if (d.y > 0.03) s = mix(s, vec3(1.0) * mix(0.16, 1.0, day), smoothstep(0.56, 0.575, n) * 0.6 + smoothstep(0.63, 0.645, n) * 0.4);
    s = mix(s, vec3(1.6, 1.35, 0.5), smoothstep(0.996, 0.9964, dot(d, star.xyz)) * step(0.0, d.y));
    return s;
}
//@ picture
vec3 picture(vec3 c, vec2 q) {
    vec2 e = screen.zw * LINE * screen.y / 720.0; float z = far(q); vec3 n = facing(q); float edge = 0.0;
    for (int i = 0; i < 4; i++) {
        vec2 o = i == 0 ? vec2(e.x, 0.0) : i == 1 ? vec2(-e.x, 0.0) : i == 2 ? vec2(0.0, e.y) : vec2(0.0, -e.y); float z2 = far(q + o);
        // Outline whole things against what lies well behind them; crease only where a surface really folds.
        edge = max(edge, smoothstep(0.08, 0.16, (z2 - z) / z) * smoothstep(1.6, 2.6, z2 - z)); if (z < 60.0 && abs(z2 - z) < 0.12 + z * 0.012) edge = max(edge, smoothstep(0.5, 0.8, 1.0 - dot(n, facing(q + o))) * 0.55);
    }
    float l = max(max(c.r, c.g), c.b), k = (floor(l * BANDS + 0.35) + 0.45) / (BANDS + 0.45);
    c = c / max(l, 0.02) * mix(l, k, 0.8); float g = dot(c, vec3(0.3, 0.6, 0.1)); c = clamp(mix(vec3(g), c, 1.12), 0.0, 1.0);
    return mix(c, vec3(0.06, 0.04, 0.12), edge * smoothstep(240.0, 50.0, z));
}
