// A small real piece of a Bloodcraft world: type a name, turn it, dig in it, build on it, let night fall.
// ground.js grows the land in a worker; this draws it (shaders.js, light.js) and listens to hands.
import { daylight, norm } from "./light.js";
import * as S from "./shaders.js";

const NAMES = ["Red Hollow", "Old Oak", "Marrowmere", "Thornwick", "Emberfall", "Quiet Fen", "Rook's Landing", "Bellwether", "Saltmoor", "Lantern Hill", "Wren", "Hearthside", "Mossgate", "Long Dusk", "Copper Kettle", "Foxglove", "Winterbourne", "Lowtide", "Harrowdeep", "Small Hours", "Kite Weather", "Bramble End", "Ninefold", "Sorrel"];
const HAND = [["", "Pick", "Breaks blocks"], ["veinmoss", "Veinmoss"], ["ribwood", "Ribwood"], ["ribplank", "Planks"], ["bonebrick", "Bricks"], ["clearglass", "Glass"], ["emberlamp", "Lamp"]];
const DAY = .19, NIGHT = .69, FOV = .50, still = matchMedia("(prefers-reduced-motion: reduce)");
const el = (tag, props = {}, ...kids) => { const e = document.createElement(tag); for (const k in props) k in e && k !== "list" ? e[k] = props[k] : e.setAttribute(k, props[k]); e.append(...kids); return e };
const icon = (d, more = "") => { const s = el("span", { className: "lw-i" }); s.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/>${more}</svg>`; return s };
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

// Matrices are column by column, as WebGL reads them.
const times = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], minus = (a, b) => a.map((x, i) => x - b[i]);
const view = (eye, to) => { const f = norm(minus(to, eye)), s = norm(cross(f, [0, 1, 0])), u = cross(s, f); return { m: [s[0], u[0], -f[0], 0, s[1], u[1], -f[1], 0, s[2], u[2], -f[2], 0, -dot(s, eye), -dot(u, eye), dot(f, eye), 1], f, s, u } };

// `fail` is called once if this browser cannot show a land; the caller then puts a picture there.
export function open(box, fail) {
  if (box.dataset.open) return; box.dataset.open = "1";
  const css = el("link", { rel: "stylesheet", href: "/live/live.css" }); document.head.append(css);
  const canvas = el("canvas", { className: "lw-land", tabIndex: 0 }); canvas.setAttribute("role", "application");
  canvas.setAttribute("aria-label", "A piece of a world. Arrows move the aim, Shift and arrows turn it, plus and minus zoom, Space uses what is in hand, 1 to 7 choose it, N brings night, Escape leaves.");
  const gl = typeof WebAssembly === "object" && typeof Worker === "function" ? canvas.getContext("webgl2", { alpha: true, antialias: true, premultipliedAlpha: true, powerPreference: "low-power" }) : null;
  if (!gl) return fail("no WebGL2 or no WebAssembly");

  const field = el("input", { type: "text", id: "lw-name", maxLength: 40, autocomplete: "off", spellcheck: false, enterKeyHint: "go" });
  const dice = el("button", { type: "button", className: "lw-dice", title: "Another name" }, icon("M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM8 8h.01M16 8h.01M12 12h.01M8 16h.01M16 16h.01")); dice.setAttribute("aria-label", "Another name");
  const form = el("form", { className: "lw-name glass" }, el("label", { htmlFor: "lw-name" }, "World"), field, dice);
  const belt = el("div", { className: "lw-belt glass" }); belt.setAttribute("role", "radiogroup"); belt.setAttribute("aria-label", "In hand");
  const hour = el("button", { type: "button", className: "lw-hour glass" }), link = el("button", { type: "button", className: "plain" }, "Copy link"), play = el("button", { type: "button", className: "act" }, "Play this world");
  const say = el("p", { className: "lw-say" }); say.setAttribute("role", "status");
  const how = el("div", { className: "lw-how glass", hidden: true }), enter = el("span", { className: "lw-enter glass" }, matchMedia("(pointer: coarse)").matches ? "Tap to dig and turn" : "Drag to turn, click to dig");
  box.replaceChildren(el("div", { className: "lw-sky" }), canvas, form, hour, enter, el("div", { className: "lw-foot" }, belt, el("div", { className: "lw-do" }, link, play)), how, say);
  box.classList.add("lw");

  // ---- The card
  const program = (vs, fs) => {
    const p = gl.createProgram(), parts = [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].map(([k, text]) => { const s = gl.createShader(k); gl.shaderSource(s, text); gl.compileShader(s); gl.attachShader(p, s); return s });
    gl.linkProgram(p); return { p, parts, at: {} };
  };
  const check = q => { if (!gl.getProgramParameter(q.p, gl.LINK_STATUS)) throw new Error(q.parts.map(s => gl.getShaderInfoLog(s)).join("\n") + gl.getProgramInfoLog(q.p)); return q };
  const u = (q, n) => q.at[n] === undefined ? q.at[n] = gl.getUniformLocation(q.p, n) : q.at[n];
  let P, depth, castTo, quads = 0, index, bits, bitBuf, cubeBuf, lay, layFb;
  const CAST = 2048;
  function build() {
    P = { land: program(S.LAND_VS, S.LAND_FS), liquid: program(S.LAND_VS, S.LIQUID_FS), depth: program(S.LAND_VS, S.DEPTH_FS), bit: program(S.BIT_VS, S.BIT_FS), lay: program(S.SCREEN_VS, S.LAY_FS) };
    index = gl.createBuffer(); quads = 0;
    depth = gl.createTexture(); gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, depth); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, CAST, CAST);
    for (const [k, v] of [[gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    castTo = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, castTo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, depth, 0); gl.drawBuffers([gl.NONE]);
    layFb = gl.createFramebuffer(); lay = gl.createVertexArray();
    const c = []; for (const [n, a, b] of [[[0, 1, 0], [0, 0, 1], [1, 0, 0]], [[0, -1, 0], [1, 0, 0], [0, 0, 1]], [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[-1, 0, 0], [0, 0, 1], [0, 1, 0]], [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [0, 1, 0], [1, 0, 0]]]) for (const [s, t] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) c.push(...n.map((x, i) => (x + a[i] * s + b[i] * t) / 2));
    bits = gl.createVertexArray(); gl.bindVertexArray(bits); cubeBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, cubeBuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(c), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    bitBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, bitBuf); for (const k of [1, 2]) { gl.enableVertexAttribArray(k); gl.vertexAttribPointer(k, 4, gl.FLOAT, false, 32, (k - 1) * 16); gl.vertexAttribDivisor(k, 1) }
    gl.bindVertexArray(null);
  }
  build();

  // ---- Pictures: a sheet is fetched when something first wears one of its pictures.
  let table, list; const sheets = new Map();
  const image = s => new Promise((ok, no) => { const i = new Image(); i.onload = () => i.decode().then(() => ok(i), () => ok(i)); i.onerror = () => no(new Error(`sheet ${s} did not load`)); i.src = `/live/sheet-${s}.webp` });
  // A bitmap spares the page the unpacking, but where the browser has no memory for it, it reaches the card empty and nobody says so. The first one is read back; if nothing came, the sheets are plain pictures.
  let bitmaps;
  function reaches(img) {
    const t = gl.createTexture(), d = new Uint8Array(img.width * 32); gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, img);
    const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE) gl.readPixels(0, 0, img.width, 8, gl.RGBA, gl.UNSIGNED_BYTE, d);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(f); gl.deleteTexture(t); return d.some(x => x);
  }
  const sheet = s => { if (!sheets.has(s)) sheets.set(s, fetch(`/live/sheet-${s}.webp`).then(r => r.blob()).then(b => createImageBitmap(b, { colorSpaceConversion: "none", premultiplyAlpha: "none" })).then(b => (bitmaps ??= reaches(b)) ? b : image(s)).catch(() => image(s))); return sheets.get(s) };
  sheet(0);
  // Every land has its pictures in two stacks of its own, colors and reliefs, just large enough.
  function shelves(l, n) {
    l.room = n; l.looks = [gl.SRGB8_ALPHA8, gl.RGBA8].map((f, k) => {
      const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D_ARRAY, t); gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 7, f, list.px, list.px, n);
      gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); const an = gl.getExtension("EXT_texture_filter_anisotropic"); if (an) gl.texParameterf(gl.TEXTURE_2D_ARRAY, an.TEXTURE_MAX_ANISOTROPY_EXT, k ? 2 : 8); return t;
    });
  }
  const sheets_of = news => { const by = new Map(); for (const [p, layer] of news) { const at = table.pics[p]; if (at < 0) continue; const s = at / list.tiles | 0; by.has(s) || by.set(s, []); by.get(s).push([at % list.tiles, layer]) } return by };
  async function hang(l, news) {
    if (!news.length) return; let by = sheets_of(news); l.all.push(...news); await Promise.all([...by.keys()].map(sheet)); if (l.gone || gl.isContextLost()) return;
    const most = l.all.reduce((n, q) => Math.max(n, q[1]), 0) + 1;
    if (most > l.room) { l.looks.forEach(t => gl.deleteTexture(t)); shelves(l, most + 12); by = sheets_of(l.all) }
    for (const [s, wants] of by) lay_out(l, await sheet(s), wants);
    if (l.gone || gl.isContextLost()) return;
    // The smaller sizes are made once, after the last sheet: that is most of the work.
    l.looks.forEach((t, k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D_ARRAY, t); gl.generateMipmap(gl.TEXTURE_2D_ARRAY) });
    again.cast = true; draw();
  }
  function lay_out(l, img, wants) {
    if (l.gone || gl.isContextLost()) return;
    const t = gl.createTexture(), q = check(P.lay); gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.useProgram(q.p); gl.uniform1i(u(q, "sheet"), 3); gl.uniform1f(u(q, "px"), list.px); gl.bindFramebuffer(gl.FRAMEBUFFER, layFb); gl.bindVertexArray(lay); gl.viewport(0, 0, list.px, list.px); gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE);
    for (const [tile, layer] of wants) {
      if (layer >= l.room) continue; gl.framebufferTextureLayer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, l.looks[0], 0, layer); gl.framebufferTextureLayer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT1, l.looks[1], 0, layer); gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
      gl.uniform2f(u(q, "at"), tile % list.across, tile / list.across | 0); gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.deleteTexture(t); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.bindVertexArray(null);
  }

  // ---- The land
  let land = null, next = null, name = "", started = 0, asked = 0; const worker = new Worker("/live/ground.js");
  const cam = { yaw: .7, pitch: .42, zoom: 1 }, aim = { x: 0, y: 0 }, again = { cast: true };
  const chunk = (l, k) => l.parts.get(k) || (l.parts.set(k, { vao: gl.createVertexArray(), buf: gl.createBuffer(), n: [0, 0, 0, 0] }), l.parts.get(k));
  function load(l, m) {
    const c = chunk(l, m.chunk), most = Math.max(...m.n) / 8; c.n = m.n; c.at = m.at;
    gl.bindVertexArray(c.vao); gl.bindBuffer(gl.ARRAY_BUFFER, c.buf); gl.bufferData(gl.ARRAY_BUFFER, m.v, gl.STATIC_DRAW); gl.enableVertexAttribArray(0);
    if (most > quads) { quads = Math.max(16384, Math.ceil(most * 1.5)); const i = new Uint32Array(quads * 6); for (let q = 0; q < quads; q++) i.set([q * 4, q * 4 + 1, q * 4 + 2, q * 4, q * 4 + 2, q * 4 + 3], q * 6); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, index); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, i, gl.STATIC_DRAW) }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, index); gl.bindVertexArray(null);
  }
  const drop = l => { l.gone = true; l.looks.forEach(t => gl.deleteTexture(t)); for (const c of l.parts.values()) { gl.deleteVertexArray(c.vao); gl.deleteBuffer(c.buf) } };
  let over = false, proven = false;
  const broken = (why = "the land could not grow") => { if (over) return; over = true; land = next = null; worker.terminate(); fail(why) };
  worker.onerror = e => { console.error(e.message, e.filename, e.lineno); broken() };
  worker.onmessage = ({ data: m }) => {
    if (m.broken) { console.error(m.broken); return broken() }
    if (m.table) { table = m.table; list = m.list; furnish(); return }
    if (m.turn !== asked) return;
    if (m.cells) { next = { ...m, parts: new Map(), got: 0, wants: [], all: [], room: 0, looks: [] }; box.dataset.seed = m.seed; box.style.setProperty("--lw-foot", 0); return }
    const l = next || land; if (!l) return;
    if (m.news) { if (l === land) hang(l, m.news); else { l.wants.push(...m.news); for (const s of sheets_of(m.news).keys()) sheet(s) } }
    if (m.chunk !== undefined) {
      load(l, m); if (l === next) { l.got++; if (l.got === l.chunks) arrive() } else { if (l.after?.has(m.chunk)) settled(l, m.chunk); again.cast = true; draw() }
    }
    if (m.whole) box.dataset.ms = Math.round(m.ms);
  };
  // Some browsers say yes to everything and draw nothing. So the first land is drawn once unseen, and a strip down its middle is read back: it has to hold some land.
  function shows(l) {
    if (!canvas.clientWidth || !canvas.clientHeight) return true; const old = land; land = l; l.grow = 1; again.cast = true; paint(.4); land = old; again.cast = true; proven = true;
    const h = canvas.height, d = new Uint8Array(16 * h * 4); gl.readPixels((canvas.width >> 1) - 8, 0, 16, h, gl.RGBA, gl.UNSIGNED_BYTE, d);
    let n = 0; for (let i = 0; i < d.length; i += 4) n += d[i + 3] > 8 && d[i] + d[i + 1] + d[i + 2] > 12; return n > 16 * h * .005;
  }
  // The new land waits for its pictures, then takes the place of the old one.
  async function arrive() {
    const l = next;
    try { await hang(l, l.wants.splice(0)); if (l !== next) return; if (!proven && !shows(l)) return broken("this browser draws nothing") } catch (e) { if (land) throw e; console.error(e); return broken() }
    if (land && !still.matches) { const old = land, g = old.grow; await run(280, t => { old.grow = g * (1 - t) }); if (l !== next) return }
    if (land) drop(land); land = l; next = null; land.grow = still.matches ? 1 : 0; again.cast = true; box.classList.add("here"); box.dataset.first = Math.round(performance.now() - started);
    if (!cam.held) { cam.yaw = l.face - (still.matches ? 0 : .6); cam.zoom = 1; cam.to = null } const from = cam.yaw; if (!still.matches) await run(1500, t => { l.grow = t; if (!hands.size) cam.yaw = from + .6 * (1 - (1 - t) ** 3) }); l.grow = 1; again.cast = true; draw(); box.dataset.done = l.name;
  }
  function visit(to, keep) {
    to = to.trim().slice(0, 40) || NAMES[0]; field.value = to; if (to === name) return; name = to; started = performance.now(); asked++; if (next) drop(next); next = null; worker.postMessage({ grow: name }); delete box.dataset.done; how.hidden = true;
    if (keep) { const a = new URL(location.href); a.searchParams.set("world", name); history.replaceState(null, "", a) }
  }

  // ---- Drawing: once for each change, and in a row only while something moves.
  let pending = 0, seenNow = true; const runs = new Set(), crumbs = []; let pop = null;
  let called = 0; const draw = () => { if (!pending && seenNow) { called = performance.now(); pending = requestAnimationFrame(frame) } };
  const run = (ms, f) => new Promise(done => { const r = { t0: 0, ms, f, done }; runs.add(r); draw() });
  new IntersectionObserver(s => { seenNow = s[s.length - 1].isIntersecting; if (seenNow) draw(); else if (pending) { cancelAnimationFrame(pending); pending = 0 } }).observe(box);
  new ResizeObserver(() => draw()).observe(canvas);
  let time = DAY, L = null, was = 0; const day = { t: DAY };
  function lights() {
    if (L && L.time === day.t) return; L = { ...daylight(day.t, [.20, .055, .06]), time: day.t }; again.cast = true;
    const open = clamp((L.star[1] + .05) / .35, 0, 1); L.film = [.86 + (1 - open) * (1 - open) * 4.8, 1 - open];
    const tone = c => `rgb(${c.map(x => Math.round(255 * Math.pow(clamp(x * L.film[0] * .62, 0, 1), 1 / 2.2))).join(" ")})`, s = box.style; s.setProperty("--lw-high", tone(L.up)); s.setProperty("--lw-low", tone(L.side.map((x, i) => x * 1.3 + L.glow[i] * .8))); s.setProperty("--lw-stars", (L.night * .9).toFixed(3));
  }
  function camera() {
    const w = canvas.clientWidth, h = canvas.clientHeight, a = w / h, l = land, small = w < 740, top = 76, foot = small ? 148 : 84, c = Math.cos(cam.pitch), s = Math.abs(Math.sin(cam.pitch)), k = 1 / Math.tan(FOV / 2);
    // Far enough that the whole piece stands between the name above and the blocks below, whichever way it is turned.
    const tall = (Math.min(l.high, l.camp[1] + 34) - l.low) / 2, up = l.camp[1] - 3 - l.low - tall, free = (h - top - foot) / h, off = (foot - top) / h;
    // Points it reaches to, as distance from the middle and height: its foot, its rim below and above, its tallest trees.
    const edge = [[8, -tall], [27, up - 8], [29, up + 5], [18, tall]], fits = r => edge.every(([d, y]) => [d, -d].every(z => Math.abs(y * c + -z * Math.sin(cam.pitch)) * k <= free * (r - z * c - y * Math.sin(cam.pitch))) && (d + 3) * k / a <= (small ? .9 : .96) * r);
    let fit = 60; while (fit < 400 && !fits(fit)) fit += 1.5; const far = fit / cam.zoom;
    const to = [0, l.low + tall, 0], eye = [to[0] + Math.sin(cam.yaw) * c * far, to[1] + Math.sin(cam.pitch) * far, to[2] + Math.cos(cam.yaw) * c * far];
    if (cam.zoom > 1 && cam.to) for (let i = 0; i < 3; i++) { const d = (cam.to[i] - to[i]) * Math.min(1, (cam.zoom - 1) / 1.2); eye[i] += d; to[i] += d }
    const n = Math.max(1, far - 75), f = far + 90, v = view(eye, to); return { eye, ...v, a, k, off, vp: times([k / a, 0, 0, 0, 0, k, 0, 0, 0, -off, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0], v.m) };
  }
  function pass(q, vp, which, depthOnly) {
    gl.useProgram(q.p); gl.uniformMatrix4fv(u(q, "vp"), false, vp); gl.uniform1i(u(q, "atlas"), 0); const g = land.grow, x = land;
    gl.uniform4f(u(q, "grow"), g * 1.16, depthOnly ? 1 : 0, 0, 0); gl.uniform2f(u(q, "span"), x.low, x.high); gl.uniform4f(u(q, "pop"), ...(pop ? [...pop.at, pop.k] : [0, 0, 0, 0]));
    for (const w of which) {
      gl.uniform1i(u(q, "kind"), w === 1 ? 1 : w > 1 ? 2 : 0);
      for (const c of x.parts.values()) if (c.n[w]) { gl.uniform3f(u(q, "origin"), ...c.at); gl.uniform3f(u(q, "home"), c.at[0] + (x.camp[0] % 1024 + 1024) % 1024, 0, c.at[2] + (x.camp[2] % 1024 + 1024) % 1024); gl.bindVertexArray(c.vao); let from = 0; for (let i = 0; i < w; i++) from += c.n[i]; gl.vertexAttribIPointer !== undefined && point(c, from); gl.drawElements(gl.TRIANGLES, c.n[w] / 8 * 6, gl.UNSIGNED_INT, 0) }
    }
  }
  const point = (c, from) => { if (c.from === from && c.bound) return; gl.bindBuffer(gl.ARRAY_BUFFER, c.buf); gl.vertexAttribIPointer(0, 2, gl.UNSIGNED_INT, 0, from * 4); c.from = from; c.bound = true };
  const shine = (q, c) => { gl.useProgram(q.p); gl.uniform1i(u(q, "shadow"), 2); gl.uniform1i(u(q, "relief"), 1); gl.uniformMatrix4fv(u(q, "to_sun"), false, L.cast); gl.uniform3f(u(q, "eye"), ...c.eye); for (const [n, v] of [["sun", L.sun], ["key", L.key], ["up_l", L.up], ["side_l", L.side], ["down_l", L.down], ["glow_l", L.glow], ["star", L.star]]) gl.uniform3f(u(q, n), ...v); gl.uniform2f(u(q, "film_k"), ...L.film); gl.uniform1f(u(q, "seen"), 1); const h = u(q, "hosts"); if (h) gl.uniform1uiv(h, [0, ...land.hosts]) };
  // While things move and the frames come slowly, the picture gets coarser; once nothing moves it is drawn sharp.
  let sharp = 1, slow = 0, rest = 0;
  function pace(ms) {
    if (document.hidden) return;
    slow += ((ms > 45 ? 1 : ms < 24 ? -1 : 0) - slow) * .4;
    if ((ms > 200 || slow > .6) && sharp > .4) { sharp = Math.max(.4, sharp * (ms > 90 ? .6 : .8)); slow = 0 } else if (slow < -.97 && sharp < 1) { sharp = Math.min(1, sharp * 1.15); slow = 0 }
  }
  function frame(now) {
    pending = 0; clearTimeout(rest); pace(performance.now() - called); const dt = Math.min(.05, (now - was) / 1000 || .016); was = now;
    for (const r of [...runs]) { r.t0 ||= now; const t = clamp((now - r.t0) / r.ms, 0, 1); r.f(t); if (t >= 1) { runs.delete(r); r.done() } }
    for (const b of crumbs) { b.v[1] -= 26 * dt; for (let i = 0; i < 3; i++) b.p[i] += b.v[i] * dt; b.age += dt; if (solid(b.p.map(Math.floor))) { b.p[1] -= b.v[1] * dt; b.v = [b.v[0] * .5, Math.abs(b.v[1]) * .28, b.v[2] * .5] } }
    for (let i = crumbs.length; i--;) if (crumbs[i].age > crumbs[i].life) crumbs.splice(i, 1);
    box.dataset.frames = +(box.dataset.frames || 0) + 1;
    if (land && !gl.isContextLost()) paint(sharp); if (runs.size || crumbs.length) draw(); else if (sharp < 1) rest = setTimeout(() => { if (land && seenNow && !gl.isContextLost()) paint(1) }, 180);
  }
  function paint(sharp) {
    lights(); const dpr = Math.min(devicePixelRatio || 1, 2) * sharp, w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr); if (!w || !h) return; if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h }
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE);
    land.looks.forEach((t, k) => { gl.activeTexture(gl.TEXTURE0 + k); gl.bindTexture(gl.TEXTURE_2D_ARRAY, t) });
    if (again.cast || land.grow < 1 || pop) {
      again.cast = false; const r = 47, y = (land.low + land.high) / 2, v = view([L.sun[0] * 80, y + L.sun[1] * 80, L.sun[2] * 80], [0, y, 0]); L.cast = times([1 / r, 0, 0, 0, 0, 1 / r, 0, 0, 0, 0, -1 / 80, 0, 0, 0, -1, 1], v.m);
      check(P.depth); gl.bindFramebuffer(gl.FRAMEBUFFER, castTo); gl.viewport(0, 0, CAST, CAST); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 2); pass(P.depth, L.cast, [0, 2], true); gl.disable(gl.POLYGON_OFFSET_FILL); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    const c = lens = camera(); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    shine(check(P.land), c); pass(P.land, c.vp, [0, 2]);
    if (crumbs.length || spot) {
      const q = check(P.bit), d = new Float32Array((crumbs.length + 12) * 8); let n = 0; const add = (p, s, t) => d.set([...p, s, ...t], n++ * 8);
      shine(q, c); gl.uniformMatrix4fv(u(q, "vp"), false, c.vp); gl.bindVertexArray(bits); gl.bindBuffer(gl.ARRAY_BUFFER, bitBuf);
      for (const b of crumbs) add(b.p, b.s * (1 - (b.age / b.life) ** 3), [...b.c, b.age]);
      if (n) { gl.uniform1f(u(q, "plain"), 0); gl.uniform2f(u(q, "turn"), 1, 0); gl.bufferData(gl.ARRAY_BUFFER, d, gl.STREAM_DRAW); gl.drawArraysInstanced(gl.TRIANGLES, 0, 36, n) }
    }
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); shine(check(P.liquid), c); pass(P.liquid, c.vp, [1]);
    if (P.liquid) { shine(P.land, c); pass(P.land, c.vp, [3]) }
    gl.disable(gl.BLEND); gl.bindVertexArray(null); mark(c);
  }

  // ---- Pointing: the block under a place on the canvas, by stepping through the cells.
  let lens = null, spot = null, tool = 0, inside = false; const hands = new Map(), ring = el("canvas", { className: "lw-ring" }); canvas.after(ring);
  const cell = ([x, y, z]) => land && x >= -land.half && x < land.half && z >= -land.half && z < land.half && y >= 0 && y < land.tall ? land.cells[x + land.half + (z + land.half) * land.half * 2 + y * land.half * land.half * 4] : 0;
  const solid = p => { const b = cell(p); return b && table.blocks[b].shape !== "liquid" && table.blocks[b].shape !== "plant" };
  function reach(px, py) {
    if (!land || !lens) return null; const w = canvas.clientWidth, h = canvas.clientHeight, x = (px / w * 2 - 1) * lens.a / lens.k, y = (1 - py / h * 2 - lens.off) / lens.k, d = norm([0, 1, 2].map(i => lens.f[i] + lens.s[i] * x + lens.u[i] * y)), p = [...lens.eye];
    // Skip to where the land begins.
    let t = 0, end = 1e9; const lo = [-land.half, 0, -land.half], hi = [land.half, land.high + 2, land.half]; for (let i = 0; i < 3; i++) { const a = (lo[i] - p[i]) / d[i], b = (hi[i] - p[i]) / d[i]; t = Math.max(t, Math.min(a, b)); end = Math.min(end, Math.max(a, b)) } if (t >= end) return null;
    const q = p.map((v, i) => Math.floor(v + d[i] * (t + 1e-4))), step = d.map(Math.sign), wait = q.map((v, i) => ((step[i] > 0 ? v + 1 : v) - p[i]) / d[i]); let face = [0, 0, 0].map((_, i) => 0);
    for (let n = 0; n < 400 && t < end; n++) { const b = cell(q); if (b && table.blocks[b].shape !== "liquid") return { at: [...q], face, b }; const i = wait[0] < wait[1] ? wait[0] < wait[2] ? 0 : 2 : wait[1] < wait[2] ? 1 : 2; t = wait[i]; q[i] += step[i]; wait[i] += Math.abs(1 / d[i]); face = [0, 0, 0]; face[i] = -step[i] }
    return null;
  }
  const point_at = (x, y) => { const s = reach(x, y), k = s && s.at + "" + s.face; if (k !== (spot && spot.at + "" + spot.face)) { spot = s; canvas.style.cursor = s ? "pointer" : "grab"; if (lens) mark(lens) } };
  function mark(c) {
    const w = canvas.clientWidth, h = canvas.clientHeight, r = ring.getContext("2d"), d = devicePixelRatio || 1; if (ring.width !== Math.round(w * d) || ring.height !== Math.round(h * d)) { ring.width = Math.round(w * d); ring.height = Math.round(h * d) } r.setTransform(d, 0, 0, d, 0, 0); r.clearRect(0, 0, w, h);
    const to = p => { const v = [0, 1, 2, 3].map(i => c.vp[i] * p[0] + c.vp[i + 4] * p[1] + c.vp[i + 8] * p[2] + c.vp[i + 12]); return [(v[0] / v[3] + 1) / 2 * w, (1 - v[1] / v[3]) / 2 * h] };
    if (spot && land && land.grow >= 1) {
      const eye = c.eye, [x, y, z] = spot.at, e = .004; r.lineJoin = "round";
      for (let a = 0; a < 3; a++) { const s = eye[a] > spot.at[a] + .5 ? 1 : 0, b = (a + 1) % 3, g = (a + 2) % 3, pts = [[0, 0], [1, 0], [1, 1], [0, 1]].map(([m, n]) => { const p = [x, y, z]; p[a] += s ? 1 + e : -e; p[b] += m; p[g] += n; return to(p) }); r.beginPath(); pts.forEach((p, i) => i ? r.lineTo(...p) : r.moveTo(...p)); r.closePath(); const on = spot.face[a] !== 0; r.fillStyle = on ? "rgb(255 236 216 / .20)" : "rgb(255 236 216 / .05)"; r.fill(); r.strokeStyle = "rgb(20 6 10 / .55)"; r.lineWidth = 3; r.stroke(); r.strokeStyle = "rgb(255 236 216 / .95)"; r.lineWidth = 1.25; r.stroke() }
    }
    if (inside === "keys") { r.beginPath(); r.arc(aim.x, aim.y, 5, 0, 7); r.lineWidth = 3; r.strokeStyle = "rgb(20 6 10 / .7)"; r.stroke(); r.lineWidth = 1.5; r.strokeStyle = "#fff3e2"; r.stroke() }
  }

  // ---- Digging and building
  const keep = (p, b) => { land.cells[p[0] + land.half + (p[2] + land.half) * land.half * 2 + p[1] * land.half * land.half * 4] = b };
  const settled = (l, k) => { const f = l.after.get(k); l.after.delete(k); f() };
  const color = b => { const t = list.tone[table.pics[table.blocks[b].side]] ?? 0x888888; return [16, 8, 0].map(s => ((t >> s & 255) / 255) ** 2.2) };
  function crumble(p, b, n) { if (still.matches) return; const c = color(b); for (let i = 0; i < n; i++) { const o = [0, 1, 2].map(() => Math.random()), k = .65 + Math.random() * .7; crumbs.push({ p: p.map((x, j) => x + .15 + o[j] * .7), v: [(o[0] - .5) * 7, 2 + Math.random() * 6, (o[2] - .5) * 7], c: c.map(x => x * k), s: .10 + Math.random() * .16, age: 0, life: .5 + Math.random() * .45 }) } }
  function dig() {
    if (!spot || !land || land.grow < 1) return; const p = spot.at, list_ = [], b = spot.b; if (p[1] < 1) return;
    // A hole beside liquid fills with it, as it does in the game, and what stood on the block falls with it.
    const wet = [[1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1], [0, 1, 0]].map(d => cell(p.map((x, i) => x + d[i]))).find(q => q && table.blocks[q].shape === "liquid") || 0;
    crumble(p, b, 16); keep(p, wet); list_.push([...p, wet]); for (let q = [p[0], p[1] + 1, p[2]]; cell(q) && table.blocks[cell(q)].shape === "plant" && !wet; q = [q[0], q[1] + 1, q[2]]) { crumble(q, cell(q), 5); keep(q, 0); list_.push([...q, 0]) }
    worker.postMessage({ put: list_ }); buzz(8); spot = null; draw(); after();
  }
  function build_on() {
    if (!spot || !land || land.grow < 1) return; const b = table.ids[HAND[tool][0]], plant = table.blocks[spot.b].shape === "plant", p = plant ? spot.at : spot.at.map((x, i) => x + spot.face[i]), at = cell(p);
    if (at && !plant && table.blocks[at].shape !== "liquid" && table.blocks[at].shape !== "plant") return; if (Math.max(Math.abs(p[0] + .5), Math.abs(p[2] + .5)) > land.half || p[1] < 1 || p[1] > 120) return;
    keep(p, b); if (p[1] > land.high) land.high = p[1]; const k = p.map(x => x + .5), l = land; pop = { at: k, k: 1 };
    (l.after ||= new Map()).set(((p[2] + l.camp[2] >> 4) - (l.camp[2] - l.half >> 4)) * 5 + (p[0] + l.camp[0] >> 4) - (l.camp[0] - l.half >> 4), () => { if (still.matches) { pop = null; return draw() } const mine = pop; run(210, t => { if (pop === mine && mine) mine.k = 1 - (1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2) }).then(() => { if (pop === mine) { pop = null; again.cast = true; draw() } }) });
    worker.postMessage({ put: [[...p, b]] }); buzz(5); spot = null; after();
  }
  const buzz = ms => { if (hands.last === "touch") navigator.vibrate?.(ms) }, after = () => { enter.hidden = true; if (hands.last !== "touch") requestAnimationFrame(() => point_at(aim.x, aim.y)) };
  const use = other => tool === 0 ? (other ? 0 : dig()) : other ? dig() : build_on();

  // ---- Hands. A finger scrolls the page until it has tapped the piece; after that it turns the land, until one leaves.
  const go = how_ => { if (inside === how_) return; inside = how_; box.classList.toggle("in", !!how_); canvas.style.touchAction = how_ ? "none" : ""; if (lens) mark(lens) };
  const here = e => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top] };
  let moved = 0, pinch = 0, hold = 0;
  canvas.addEventListener("pointerdown", e => {
    const [x, y] = here(e), touch = e.pointerType === "touch"; hands.last = e.pointerType; if (touch && inside !== "hand") { hands.tap = [x, y, e.timeStamp]; return }
    canvas.setPointerCapture(e.pointerId); hands.set(e.pointerId, [x, y]); moved = 0; [aim.x, aim.y] = [x, y]; if (hands.size === 2) { const [a, b] = [...hands.values()]; pinch = Math.hypot(a[0] - b[0], a[1] - b[1]); moved = 99 } if (!touch) go("hand"); point_at(x, y);
  });
  canvas.addEventListener("pointermove", e => {
    const [x, y] = here(e), old = hands.get(e.pointerId); if (!old) { if (e.pointerType !== "touch") { [aim.x, aim.y] = [x, y]; point_at(x, y) } return }
    const dx = x - old[0], dy = y - old[1]; moved += Math.hypot(dx, dy); hands.set(e.pointerId, [x, y]);
    if (hands.size === 2) { const [a, b] = [...hands.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d; turn(dx / 2, dy / 2) } else if (moved > (e.pointerType === "touch" ? 9 : 4)) { spot = null; turn(dx, dy) }
  });
  const up = e => { if (!hands.delete(e.pointerId)) return; pinch = 0; if (hands.size || moved > (e.pointerType === "touch" ? 9 : 4) || e.type !== "pointerup") return; const [x, y] = here(e); point_at(x, y); use(e.button === 2 || e.shiftKey) };
  canvas.addEventListener("pointerup", up); canvas.addEventListener("pointercancel", up);
  canvas.addEventListener("click", e => { if (e.pointerType === "touch" || hands.last === "touch") { if (inside !== "hand") { go("hand"); enter.hidden = true; tell("Tap to dig. Drag to turn. Tap outside to scroll on.") } } });
  canvas.addEventListener("contextmenu", e => e.preventDefault());
  canvas.addEventListener("pointerleave", () => { if (!hands.size && inside !== "keys") { spot = null; if (lens) mark(lens) } });
  document.addEventListener("pointerdown", e => { if (inside && !box.contains(e.target)) go(false) });
  // The wheel scrolls the page until one has taken hold of the land.
  canvas.addEventListener("wheel", e => { if (inside !== "hand" && !e.ctrlKey) return; e.preventDefault(); zoom(Math.exp(-e.deltaY * (e.deltaMode ? .05 : .0016)), ...here(e)) }, { passive: false });
  const turn = (dx, dy) => { const k = 3.4 / Math.min(700, canvas.clientWidth); cam.yaw -= dx * k * 1.6; cam.pitch = clamp(cam.pitch + dy * k, -.62, 1.35); enter.hidden = true; draw() };
  function zoom(k, x, y) { const s = cam.zoom <= 1.05 || !cam.to ? reach(x ?? canvas.clientWidth / 2, y ?? canvas.clientHeight / 2) : null; if (s && k > 1) cam.to = s.at; cam.zoom = clamp(cam.zoom * k, .8, 6); if (cam.zoom <= 1) cam.to = null; draw() }
  canvas.addEventListener("focus", () => { if (canvas.matches(":focus-visible") && !hands.size) { if (!aim.x) { aim.x = canvas.clientWidth / 2; aim.y = canvas.clientHeight / 2 } go("keys"); point_at(aim.x, aim.y); tell("Arrows aim, Shift and arrows turn, Space uses what is in hand.") } });
  canvas.addEventListener("blur", () => { go(false); spot = null; if (lens) mark(lens) });
  canvas.addEventListener("keydown", e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return; const arrow = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; let ate = true;
    if (arrow) { if (!aim.x) { aim.x = canvas.clientWidth / 2; aim.y = canvas.clientHeight / 2 } go("keys"); if (e.shiftKey) { turn(-arrow[0] * 26, -arrow[1] * 20); requestAnimationFrame(() => point_at(aim.x, aim.y)) } else { const s = Math.max(6, canvas.clientHeight / 74 * cam.zoom); aim.x = clamp(aim.x + arrow[0] * s, 0, canvas.clientWidth); aim.y = clamp(aim.y + arrow[1] * s, 0, canvas.clientHeight); point_at(aim.x, aim.y); if (lens) mark(lens) } }
    else if (e.key === " " || e.key === "Enter") { if (!e.repeat) { hands.last = "keys"; go("keys"); point_at(aim.x, aim.y); use(e.shiftKey) } } else if (e.key === "+" || e.key === "=") zoom(1.25, aim.x, aim.y); else if (e.key === "-") zoom(.8, aim.x, aim.y); else if (e.key >= "1" && e.key <= String(HAND.length)) take(+e.key - 1); else if (e.key === "n" || e.key === "N") hour.click(); else if (e.key === "Escape") { canvas.blur(); go(false) } else ate = false;
    if (ate) e.preventDefault();
  });

  // ---- What stands around it
  let saying = 0; const tell = t => { say.textContent = t; say.classList.add("on"); clearTimeout(saying); saying = setTimeout(() => say.classList.remove("on"), 4200) };
  const take = k => { tool = k; [...belt.children].forEach((b, i) => { b.setAttribute("aria-checked", i === k); b.tabIndex = i === k ? 0 : -1 }) };
  for (const [k, [, label]] of HAND.entries()) { const b = el("button", { type: "button", title: `${label} (${k + 1})` }); b.setAttribute("role", "radio"); b.setAttribute("aria-label", label); b.append(k ? el("canvas", { width: 96, height: 96 }) : icon("M4.5 6.5C9 2.5 16 3 20.5 9.500M14.300 7.700L4 20.500M11.500 5.200L16.800 10")); b.onclick = () => take(k); belt.append(b) }
  belt.addEventListener("keydown", e => { const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (d) { e.preventDefault(); take((tool + d + HAND.length) % HAND.length); belt.children[tool].focus() } }); take(0);
  // The blocks in hand, drawn as small cubes from the first sheet.
  async function furnish() {
    const img = await sheet(0); for (const [k, [id]] of HAND.entries()) if (k) {
      const c = belt.children[k].firstChild.getContext("2d", { willReadFrequently: true }), b = table.blocks[table.ids[id]], tile = p => { const t = table.pics[p]; return [t % list.across * list.px, (t / list.across | 0) * list.px] };
      for (const [p, m, shade] of [[b.top, [.62, .31, -.62, .31, 48, 6], 0], [b.side, [.62, .31, 0, .70, 8, 26], .16], [b.side, [.62, -.31, 0, .70, 48, 46], .38]]) { c.setTransform(...m.map((x, i) => i < 4 ? x : x)); if (id === "clearglass") c.globalAlpha = .55; c.drawImage(img, ...tile(p), list.px, list.px, 0, 0, 64.6, 64.6); c.globalAlpha = 1; c.fillStyle = `rgb(20 4 10 / ${id === "emberlamp" ? shade / 2 : shade})`; c.fillRect(0, 0, 64.6, 64.6) }
    }
  }
  let dark = false; const dress = () => { hour.replaceChildren(dark ? icon("M12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600L7 7M17 17l1.400 1.400M18.400 5.600L17 7M7 17l-1.400 1.400", '<circle cx="12" cy="12" r="4"/>') : icon("M20 14.500A8.500 8.500 0 0 1 9.500 4 8.500 8.500 0 1 0 20 14.500z"), dark ? "Day" : "Night"); hour.setAttribute("aria-label", dark ? "Let it be day" : "Let night fall") }; dress();
  let dusk = 0; hour.onclick = () => { dark = !dark; dress(); const mine = ++dusk, from = day.t, to = dark ? NIGHT : from > .5 ? DAY + 1 : DAY; if (still.matches) { day.t = to % 1; draw() } else run(2600, t => { if (mine !== dusk) return; const s = t * t * (3 - 2 * t); day.t = (from + (to - from) * s) % 1 }) };
  let typing = 0; field.addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(() => { if (field.value.trim()) { const v = field.value; visit(v, true); field.value = v } }, 450) });
  form.addEventListener("submit", e => { e.preventDefault(); clearTimeout(typing); visit(field.value, true); field.blur() });
  dice.onclick = () => { let n = name; while (n === name) n = NAMES[Math.random() * NAMES.length | 0]; visit(n, true) };
  const address = () => { const a = new URL(box.dataset.link || location.pathname, location.href); a.searchParams.set("world", name); a.hash = box.id || ""; return a.href };
  const copy = async (t, done) => { try { await navigator.clipboard.writeText(t); tell(done) } catch { const i = el("textarea", { value: t }); document.body.append(i); i.select(); const ok = document.execCommand("copy"); i.remove(); tell(ok ? done : t) } };
  link.onclick = () => copy(address(), `Link to ${name} copied.`);
  play.onclick = () => { if (!how.hidden) { how.hidden = true; return } const shut = el("button", { type: "button", className: "lw-shut" }, icon("M6 6l12 12M18 6L6 18")); shut.setAttribute("aria-label", "Close"); shut.onclick = () => { how.hidden = true; play.focus() }; const c = el("button", { type: "button", className: "plain" }, "Copy the name"); c.onclick = () => copy(name, `${name} copied.`);
    how.replaceChildren(shut, el("p", { className: "lw-t" }, "This is a real place"), el("p", {}, "Start Bloodcraft, make a new world and type this as its seed. You wake up right here, with all the land around it."), el("p", { className: "lw-of" }, table ? `As Bloodcraft ${table.version.replace("v", "")} makes it.` : ""), el("div", { className: "lw-seed" }, el("output", {}, name), c), el("a", { href: box.dataset.get || "/#download" }, "Get Bloodcraft")); how.hidden = false; shut.focus() };
  how.addEventListener("keydown", e => { if (e.key === "Escape") { how.hidden = true; play.focus() } });
  canvas.addEventListener("webglcontextlost", e => e.preventDefault());
  canvas.addEventListener("webglcontextrestored", () => { if (over) return; build(); land = null; const n = name; name = ""; visit(n) });

  visit(new URLSearchParams(location.search).get("world") || box.dataset.world || NAMES[0]);
  box.lw = { cam, day, draw, reach: (x, y) => reach(x, y), get land() { return land }, get spot() { return spot } };
}
