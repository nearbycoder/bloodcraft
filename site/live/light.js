// The color of light at an hour, by the game's own sums (game/atmosphere.blood): sunlight scattered through air.
const BR = [.0058, .017, .033], BA = [.0006, .0034, .0002], BM = .0021;
const add = (a, b) => a.map((x, i) => x + b[i]), mul = (a, k) => a.map(x => x * k), by = (a, b) => a.map((x, i) => x * b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const norm = v => mul(v, 1 / Math.hypot(...v));
const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), up_ = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t) }, toward = (a, b, t) => a.map((x, i) => x + (b[i] - x) * t);
const column = (X, h, c) => { const s = Math.sqrt(X + h); return c >= 0 ? s / (s * c + 1) * Math.exp(-h) : 2 * Math.sqrt(Math.sqrt(1 - c * c) * (X + h)) * Math.exp(clamp(X - Math.sqrt(1 - c * c) * (X + h), -60, 40)) - s / (1 - s * c) * Math.exp(-h) };
const through = (h, c) => { const a = 8 * clamp(column(795, h / 8, c), 0, 1e5), m = BM * 1.32 * clamp(column(5300, h / 1.2, c), 0, 1e5); return [0, 1, 2].map(k => Math.exp(-(BR[k] + BA[k]) * a - m)) };
function scatter(d, s, e) {
  const R = 6360.05, far = -R * d[1] + Math.sqrt(R * R * d[1] * d[1] + 6420 * 6420 - R * R), c = dot(d, s), pr = .0597 * (1 + c * c), pm = .0597 * .84 * (1 + c * c) / (2.58 * Math.pow(1.58 - 1.523 * c, 1.5)), sum = [0, 0, 0], od = [0, 0, 0];
  for (let i = 1, t0 = 0; i <= 8; i++) {
    const t1 = far * (i / 8) ** 2, t = (t0 + t1) / 2, dt = t1 - t0, p = [d[0] * t, R + d[1] * t, d[2] * t], r = Math.hypot(...p), h = clamp(r - 6360, 0, 100), rr = Math.exp(-h / 8), rm = Math.exp(-h / 1.2), mu = dot(p, s) / r, l = through(h, mu), ms = .042 * up_(-.16, .22, mu); t0 = t1;
    for (let k = 0; k < 3; k++) { const x = (BR[k] + BA[k]) * rr + BM * 1.1 * rm; sum[k] += Math.exp(-(od[k] + x * dt * .5)) * dt * (l[k] * (BR[k] * rr * pr + BM * rm * pm) + Math.pow(l[k], .45) * (BR[k] * rr + BM * rm) * ms); od[k] += x * dt }
  }
  return by(sum, e);
}
// `time` as the game counts it: 0 sunrise, a quarter noon, a half sunset.
export function daylight(time, ground) {
  const a = time * Math.PI * 2, star = norm([Math.cos(a), Math.sin(a), .42]), moon = mul(star, -1), night = up_(.10, -.12, star[1]), starC = [8.2, 7.8, 7.2], moonC = [.105, .135, .175], day = star[1] > -.035, sun = day ? star : moon;
  const key = mul(by(through(0, sun[1]), day ? starC : moonC), (day ? .31 : .95) * up_(-.035, .05, sun[1])), flat = norm([star[0], 0, star[2]]);
  let up = [0, 0, 0], near = [0, 0, 0], far = [0, 0, 0];
  for (let i = 0; i < 3; i++) for (let j = 0; j < 4; j++) {
    const y = [.12, .45, .88][i], r = Math.sqrt(1 - y * y), t = (j + .5) * Math.PI / 4, d = [(flat[0] * Math.cos(t) - flat[2] * Math.sin(t)) * r, y, (flat[2] * Math.cos(t) + flat[0] * Math.sin(t)) * r], l = add(scatter(d, star, mul(starC, 2.6)), scatter(d, moon, mul(moonC, 2.6))), w = [.14, .08, .03][i];
    up = add(up, mul(l, [.05, .09, .11][i])); if (j < 2) near = add(near, mul(l, w)); else far = add(far, mul(l, w));
  }
  const air = mul([.0016, .003, .0062], night); up = add(up, air);
  const down = mul(by(ground, add(mul(key, clamp(sun[1], 0, 1)), up)), .62), side = add(add(far, mul(air, .6)), mul(down, .85));
  return { star, sun, night, key, up: mul(up, 1.15), side, down, glow: near.map((x, i) => clamp(x - far[i], 0, 9)) };
}
