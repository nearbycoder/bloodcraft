// The whole world on the sea floor: light from far above, drifting weed, slow swells.
//@ knob SWAY 0.16 0 0.6 how far things drift
//@ shafts 0
//@ shape
vec3 shape(vec3 p) { float t = clock.x * 0.7, h = clamp((p.y - 30.0) * 0.02, 0.0, 1.0); return p + vec3(sin(t + p.y * 0.35 + p.z * 0.11), sin(t * 0.8 + p.x * 0.15) * 0.35, cos(t * 0.9 + p.y * 0.31 + p.x * 0.13)) * SWAY * h; }
//@ light
float net(vec2 p) { float t = clock.x; float w = 1.0 - abs(texture(noise, p + t * 0.016).g - texture(noise, p.yx * 1.3 - t * 0.013).g) * 3.0; return pow(max(w, 0.0), 7.0); }
vec3 shade(vec3 lit, vec3 c, vec3 n, vec3 world) {
#ifdef STAGE_LIQUID
    // A lake down here is brine: heavier, paler, lying still.
    return vec3(0.05, 0.42, 0.44) * (0.35 + net(world.xz * 0.06) * 1.6) + lit * vec3(0.02, 0.06, 0.07);
#endif
    float l = net((world.xz + world.y * 0.35) * 0.11), top = clamp(n.y * 0.6 + 0.4, 0.0, 1.0);
    return lit * vec3(0.32, 0.80, 0.92) + c * vec3(0.25, 1.0, 0.95) * (l * 3.6 + 0.10) * top * (0.25 + sun.w) * smoothstep(0.0, 0.4, fog.w + 0.3);
}
//@ air
vec3 air_look(vec3 hazed, vec3 bare, vec3 world) {
    float r = length(world - eye.xyz); vec3 T = exp(-r * vec3(0.060, 0.021, 0.017)); float up = clamp((world.y - eye.y) / max(r, 1.0) * 0.5 + 0.5, 0.0, 1.0);
    return bare * T + mix(vec3(0.002, 0.030, 0.060), vec3(0.03, 0.30, 0.36), up * up) * (0.25 + 0.75 * sun.w) * (1.0 - T);
}
//@ sky
vec3 heaven(vec3 c, vec3 d) {
    float up = clamp(d.y * 0.5 + 0.5, 0.0, 1.0); vec3 s = mix(vec3(0.002, 0.030, 0.060), vec3(0.03, 0.30, 0.36), up * up) * (0.25 + 0.75 * sun.w);
    // The surface, far overhead, broken by waves, with the sun behind it.
    if (d.y > 0.05) { vec2 p = d.xz / d.y; float w = 1.0 - abs(texture(noise, p * 0.09 + clock.x * 0.007).g - texture(noise, p.yx * 0.12 - clock.x * 0.006).g) * 2.6; float near_sun = pow(max(dot(d, normalize(vec3(star.x, abs(star.y) + 0.3, star.z))), 0.0), 7.0); s += vec3(0.35, 1.0, 0.95) * pow(max(w, 0.0), 5.0) * smoothstep(0.05, 0.6, d.y) * (0.10 + near_sun * 1.7) * sun.w; }
    return s;
}
//@ picture
vec3 picture(vec3 c, vec2 q) {
    vec2 w = vec2(sin(q.y * 11.0 + clock.x * 1.1), cos(q.x * 9.0 + clock.x * 0.9)) * 0.0022; c = see(q + w); float z = far(q);
    // Shafts from the surface, and specks hanging in the water.
    float a = (q.x - 0.5) * 1.6 + (1.0 - q.y) * 0.25, s = texture(noise, vec2(a * 0.42 + clock.x * 0.004, clock.x * 0.006)).r * texture(noise, vec2(a * 1.1 - clock.x * 0.006, 0.4)).r; c += vec3(0.18, 0.55, 0.52) * smoothstep(0.20, 0.50, s) * q.y * q.y * 0.55 * smoothstep(4.0, 40.0, z) * sun.w;
    vec2 p = q * vec2(screen.x / screen.y, 1.0) * 26.0 + vec2(sin(clock.x * 0.2), clock.x * 0.12), g = floor(p); vec2 r = fract(sin(vec2(dot(g, vec2(127.1, 311.7)), dot(g, vec2(269.5, 183.3)))) * 43758.5); c += vec3(0.5, 0.9, 0.85) * smoothstep(0.05, 0.0, length(fract(p) - r)) * step(0.72, r.x) * 0.45;
    vec2 v = q - 0.5; return c * (1.08 - dot(v, v) * 0.9);
}
