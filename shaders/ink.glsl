// Pen and ink on old paper: outlines, hatching, and a wash of the scene's own color.
//@ knob WASH 0.34 0 1 how much color soaks into the paper
//@ knob LINE 1.3 0.5 4 thickness of the outlines in pixels
float grain(vec2 p) { return texture(noise, p).b; }

//@ picture
float lines(vec2 px, float a, float gap, float wide) {
    vec2 d = vec2(cos(a), sin(a)); float t = dot(px, d) + grain(px * 0.004) * 5.0;
    return smoothstep(wide + 0.7, wide - 0.2, abs(fract(t / gap) - 0.5) * gap);
}
vec3 picture(vec3 c, vec2 q) {
    float k = screen.y / 720.0; vec2 px = q * screen.xy / k;
    // A hand is never quite steady.
    vec2 w = (texture(noise, px * 0.0016).gb - 0.5) * 2.6 * screen.zw * k; vec2 p = q + w, e = screen.zw * LINE * k;
    float z = far(p); vec3 n = facing(p); float edge = 0.0;
    for (int i = 0; i < 4; i++) {
        vec2 o = vec2(i < 2 ? e.x : -e.x, (i & 1) == 0 ? e.y : -e.y); float z2 = far(p + o);
        edge += smoothstep(0.05, 0.16, abs(z2 - z) / z) + (z < 160.0 && z2 < 160.0 ? smoothstep(0.35, 0.8, 1.0 - dot(n, facing(p + o))) : 0.0);
    }
    edge = clamp(edge * 0.55, 0.0, 1.0) * smoothstep(260.0, 60.0, z * step(z, 600.0) + 0.0);
    vec3 s = see(p); float l = pow(dot(s, vec3(0.3, 0.59, 0.11)), 0.8);
    float ink = 0.0;
    ink = max(ink, lines(px, 0.75, 5.0, 0.55) * smoothstep(0.62, 0.48, l));
    ink = max(ink, lines(px, 2.35, 5.0, 0.60) * smoothstep(0.42, 0.30, l));
    ink = max(ink, lines(px, 0.10, 4.0, 0.75) * smoothstep(0.25, 0.15, l));
    ink = max(ink * 0.72, edge * (0.75 + 0.25 * grain(px * 0.01)));
    float fiber = grain(px * 0.0021) * 0.5 + grain(px * 0.013) * 0.3 + grain(px * 0.05) * 0.2;
    vec3 paper = vec3(0.945, 0.905, 0.815) * (0.93 + 0.13 * fiber); vec2 v = q - 0.5; paper *= 1.0 - dot(v, v) * 0.35;
    vec3 wash = mix(vec3(1.0), pow(s, vec3(0.6)) * 1.08, WASH * smoothstep(0.25, 0.65, fiber + 0.25));
    return mix(paper * wash, vec3(0.13, 0.10, 0.11), ink * 0.92);
}
