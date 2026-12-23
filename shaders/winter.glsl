// The same land after a month of snow: drifts on every ledge, blue shade, breath in the air.
//@ knob SNOW 1.0 0 1.5 how deep it lies
//@ shafts 0.35
float bed(vec2 p) { return texture(noise, p * 0.037).r * 0.6 + texture(noise, p * 0.21).r * 0.4; }
//@ paint
vec3 paint(vec3 c, vec3 n, vec3 world, vec2 uv) {
    float l = dot(c, vec3(0.3, 0.6, 0.1)); c = mix(vec3(l), c, 0.62) * vec3(0.86, 0.95, 1.10);
#ifdef STAGE_BLOCKS
    float b = bed(world.xz), lie = 0.0;
    if (n.y > 0.5) lie = smoothstep(0.30, 0.42, b + SNOW * 0.35);
    // On walls it clings to the top of each block, in a ragged line.
    else if (n.y > -0.5) { float h = fract(world.y - 0.001), hang = 0.80 - SNOW * 0.10 + (texture(noise, vec2(world.x + world.z, floor(world.y)) * 0.29).g - 0.5) * 0.55; lie = smoothstep(hang, hang + 0.05, h) * 0.95; }
    vec3 snow = vec3(0.80, 0.88, 0.98) * (0.86 + 0.20 * texture(noise, world.xz * 0.9 + world.y * 0.3).b);
    float glint = step(0.93, texture(noise, world.xz * 3.7 + eye.xz * 0.011).b) * n.y; c = mix(c, snow + max(glint, 0.0) * 0.5, clamp(lie, 0.0, 1.0));
#endif
    return c;
}
//@ air
vec3 air_look(vec3 hazed, vec3 bare, vec3 world) { float r = length(world - eye.xyz), g = dot(hazed, vec3(0.33)); vec3 mist = (up_l.rgb * 0.55 + side_l.rgb * 0.5) * vec3(0.92, 1.0, 1.10); return mix(mix(hazed, vec3(g) * vec3(0.9, 1.0, 1.15), 0.5), mist, (1.0 - exp(-r * 0.0085)) * 0.8 * fog.w); }
//@ sky
vec3 heaven(vec3 c, vec3 d) { float g = dot(c, vec3(0.33)); return mix(c, vec3(g) * vec3(0.90, 1.0, 1.12), 0.72); }
//@ picture
vec3 picture(vec3 c, vec2 q) {
    // Falling snow, in three depths; what stands close hides the far flakes.
    float z = far(q), a = screen.x / screen.y, s = 0.0; float yaw = atan(fwd.x, fwd.z), up = fwd.y;
    for (int i = 0; i < 4; i++) {
        float k = 6.0 + float(i) * 7.0, dist = 3.0 + float(i) * 6.0; vec2 p = vec2((q.x - 0.5) * a - yaw * 1.4, q.y + up * 1.2) * k + vec2(sin(clock.x * 0.5 + float(i)) * 0.4 + clock.x * 0.25, clock.x * (1.5 + float(i) * 0.35)), g = floor(p);
        vec2 r = fract(sin(vec2(dot(g, vec2(127.1, 311.7)), dot(g, vec2(269.5, 183.3)))) * 43758.5453); float f = length(fract(p) - 0.25 - r * 0.5); s += smoothstep(0.075 + 0.05 * r.x, 0.0, f) * step(dist, z) * (0.95 - float(i) * 0.14);
    }
    c = mix(c, c * vec3(0.95, 1.0, 1.06), 0.7); return mix(c, vec3(0.97, 0.98, 1.0), clamp(s, 0.0, 0.92) * clamp(0.35 + sun.w, 0.0, 1.0));
}
