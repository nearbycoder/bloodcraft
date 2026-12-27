// Keeps the land. The game's own generator and mesher (land.wasm, made by tools/island) run in here, away from the page.
// The page sends { grow: name } and { put: [[x, y, z, cell], ...] }; back come the cut-out cells and triangles, chunk by chunk.
const HALF = 28, WIDE = HALF * 2, TALL = 128, CELLS = 32768, SIDE = 5;
let e, table, room, n4, words, out, outRoom = 1200000, turn = 0, land = null;

const bytes = (at, n) => new Uint8Array(e.memory.buffer, at, n), u32 = (at, n) => new Uint32Array(e.memory.buffer, at, n);
const take = n => { const p = e.blood_alloc(n, 16) >>> 0; if (!p) throw new Error("no memory"); return p };

const listed = fetch(new URL("pictures.json", self.location.href)).then(r => r.json());
const ready = (async () => {
  const from = new URL("land.wasm", self.location.href), [wasm, list] = await Promise.all([
    WebAssembly.instantiateStreaming ? WebAssembly.instantiateStreaming(fetch(from), {}).catch(async () => WebAssembly.instantiate(await (await fetch(from)).arrayBuffer(), {})) : fetch(from).then(r => r.arrayBuffer()).then(b => WebAssembly.instantiate(b, {})),
    listed]);
  e = wasm.instance.exports; e.__wasm_call_ctors?.();
  room = take(9 * CELLS * 4); out = take(outRoom * 4); n4 = take(16); words = take(1024);
  const size = e.isle_table(words, 0), at = take(size); e.isle_table(at, size);
  table = { blocks: [], pics: [], hosts: [], ids: {} };
  for (const l of new TextDecoder().decode(bytes(at, size).slice()).trim().split("\n")) {
    const w = l.split(" ");
    if (w[0] === "b") { table.ids[w[1]] = table.blocks.length; table.blocks.push({ name: w[1], shape: w[2], open: w[3] === "1", top: +w[4], side: +w[5], bottom: +w[6], glow: +w[7] }) }
    else if (w[0] === "p") table.pics.push(list.at[w[1]] ?? -1); else if (w[0] === "v") table.version = w[1]; else table.hosts = w.slice(1).map(Number);
  }
  e.blood_free(at, size);
  postMessage({ table: { blocks: table.blocks, ids: table.ids, pics: table.pics, version: table.version }, list });
})();
ready.catch(err => postMessage({ broken: String(err) }));

const hash = (x, z) => { let h = Math.imul(x, 0x9e3779b1) ^ Math.imul(z, 0xc2b2ae3d); h = Math.imul(h ^ h >>> 15, 0x2c1b3c6d); return ((h ^ h >>> 13) >>> 0) / 4294967296 };
const soft = (x, z) => { const i = Math.floor(x), j = Math.floor(z), u = x - i, v = z - j, s = u * u * (3 - 2 * u), t = v * v * (3 - 2 * v); return (hash(i, j) * (1 - s) + hash(i + 1, j) * s) * (1 - t) + (hash(i, j + 1) * (1 - s) + hash(i + 1, j + 1) * s) * t };

// How low the cut goes in a column: straight down at the rim, then tapering to a ragged foot.
function foot(u, v, level) {
  const d = Math.pow(Math.pow(Math.abs(u + .5) / HALF, 5) + Math.pow(Math.abs(v + .5) / HALF, 5), .2) + (soft(u / 5 + 40, v / 5 + 90) - .5) * .05;
  if (d > .985) return TALL;
  const deep = Math.pow(1 - Math.pow(Math.min(1, Math.hypot(u, v) / (HALF * 1.22)), 1.7), .9);
  return Math.max(1, Math.round(level - 5 - deep * 27 * (.62 + .76 * soft(u / 6, v / 6)) - soft(u / 2.5 + 9, v / 2.5) * 3.5 - hash(u, v) * 1.6));
}

const slot = (l, x, z) => (z >> 4) - l.cz0 < 0 || (z >> 4) - l.cz0 >= SIDE || (x >> 4) - l.cx0 < 0 || (x >> 4) - l.cx0 >= SIDE ? -1 : (z >> 4) - l.cz0 === SIDE ? -1 : ((z >> 4) - l.cz0) * SIDE + (x >> 4) - l.cx0;
const inner = (x, y, z) => (x & 15) + (z & 15) * 16 + y * 256;

function mesh(l, k) {
  const cx = l.cx0 + k % SIDE, cz = l.cz0 + (k / SIDE | 0); let tall = 0, have = 0;
  for (let j = 0; j < 9; j++) { const a = k % SIDE + j % 3 - 1, b = (k / SIDE | 0) + (j / 3 | 0) - 1; if (a < 0 || b < 0 || a >= SIDE || b >= SIDE || l.tops[b * SIDE + a] < 0) continue; have |= 1 << j; tall = Math.max(tall, l.tops[b * SIDE + a]) }
  tall = Math.min(TALL, tall + 3); const part = tall * 256;
  for (let j = 0; j < 9; j++) if (have >> j & 1) u32(room + j * part * 4, part).set(l.cells[((k / SIDE | 0) + (j / 3 | 0) - 1) * SIDE + k % SIDE + j % 3 - 1].subarray(0, part));
  e.isle_mesh(room, 9 * part, have, tall, cx, cz, out, outRoom, n4, 4);
  const n = [...u32(n4, 4)], all = n[0] + n[1] + n[2] + n[3];
  if (all > outRoom) { e.blood_free(out, outRoom * 4); outRoom = all * 2; out = take(outRoom * 4); return mesh(l, k) }
  const v = u32(out, all).slice();
  // A picture's number becomes its place on the card, with how it may be moved about in the bits above.
  for (let i = 0; i < all; i += 2) {
    const fine = i >= n[0] + n[1], lo = v[i], hi = v[i + 1], p = fine ? hi & 0x3fff | (lo >>> 30 & 1) << 14 : hi & 1023 | (lo >>> 27) << 10, q = l.place(p);
    if (fine) { v[i] = lo & ~(1 << 30); v[i + 1] = hi & ~0x3fff | q } else { v[i] = lo & 0x7ffffff | (q >>> 10) << 27; v[i + 1] = hi & ~1023 | q & 1023 }
  }
  const news = l.news.splice(0); postMessage({ turn: l.turn, chunk: k, at: [cx * 16 - l.camp[0], 0, cz * 16 - l.camp[2]], n, v, news }, [v.buffer]);
}

async function grow(name) {
  const mine = ++turn; await ready; if (mine !== turn) return;
  const t0 = performance.now(), b = new TextEncoder().encode(name).slice(0, 1000); bytes(words, b.length).set(b);
  const seed = Math.max(0, e.isle_seed(words, b.length)); e.isle_camp(seed, n4, 3);
  const camp = [...new Int32Array(e.memory.buffer, n4, 3)], [x0, , z0] = camp, [cx0, cz0] = [x0 - HALF >> 4, z0 - HALF >> 4];
  const l = { turn: mine, camp, cx0, cz0, cells: [], tops: [], news: [], layers: new Map() };
  l.place = p => { let q = l.layers.get(p); if (q === undefined) { q = l.layers.size + 1; l.layers.set(p, q); l.news.push([p, q]) } const how = table.pics[p] < 0 ? 0 : hows[table.pics[p]]; return q & 1023 | how << 10 };
  const hows = (await listed).how, level = camp[1] - 3;
  for (let k = 0; k < SIDE * SIDE; k++) {
    if (k % 5 === 4) { await 0; if (mine !== turn) return }
    const cx = cx0 + k % SIDE, cz = cz0 + (k / SIDE | 0), c = new Uint32Array(CELLS); l.cells.push(c); l.tops.push(-1);
    if (cx * 16 >= x0 + HALF || cz * 16 >= z0 + HALF) continue;
    e.isle_chunk(seed, cx, cz, room, CELLS); const from = u32(room, CELLS);
    for (let z = 0; z < 16; z++) for (let x = 0; x < 16; x++) {
      const u = cx * 16 + x - x0, v = cz * 16 + z - z0; if (u < -HALF || v < -HALF || u >= HALF || v >= HALF) continue;
      for (let y = foot(u, v, level); y < TALL; y++) c[x + z * 16 + y * 256] = from[x + z * 16 + y * 256];
    }
  }
  // What hangs in the air because its tree or rock stood outside the cut goes too: the largest piece that holds together stays.
  // The search begins under the middle; a crown up there may touch nothing else, so the first piece found need not be the land.
  const cell = new Uint16Array(WIDE * WIDE * TALL), seen = new Uint8Array(cell.length), q = new Int32Array(cell.length), LAYER = WIDE * WIDE; let head = 0, tail = 0, all = 0, best = [0, 0];
  const at = (u, y, v) => u + HALF + (v + HALF) * WIDE + y * LAYER;
  for (let v = -HALF; v < HALF; v++) for (let u = -HALF; u < HALF; u++) { const c = l.cells[slot(l, x0 + u, z0 + v)]; for (let y = 0; y < TALL; y++) if (cell[at(u, y, v)] = c[inner(x0 + u, y, z0 + v)] & 65535) all++ }
  for (let k = 0, from = at(0, level, 0); k < cell.length && best[1] - best[0] <= all / 2; k++) {
    const s = (from - k + cell.length) % cell.length; if (!cell[s] || seen[s]) continue; const start = tail; q[tail++] = s; seen[s] = 1;
    while (head < tail) {
      const i = q[head++], x = i % WIDE, z = (i / WIDE | 0) % WIDE;
      for (const j of [x > 0 ? i - 1 : -1, x < WIDE - 1 ? i + 1 : -1, z > 0 ? i - WIDE : -1, z < WIDE - 1 ? i + WIDE : -1, i - LAYER, i + LAYER]) if (j >= 0 && j < cell.length && cell[j] && !seen[j]) { seen[j] = 1; q[tail++] = j }
    }
    if (tail - start > best[1] - best[0]) best = [start, tail];
  }
  seen.fill(0); for (let i = best[0]; i < best[1]; i++) seen[q[i]] = 1;
  let low = TALL, high = 0;
  for (let i = 0; i < cell.length; i++) if (cell[i]) {
    const y = i / LAYER | 0, x = x0 + i % WIDE - HALF, z = z0 + (i / WIDE | 0) % WIDE - HALF, k = slot(l, x, z);
    if (!seen[i]) { cell[i] = 0; l.cells[k][inner(x, y, z)] = 0; continue }
    if (y < low) low = y; if (y > high) high = y; if (y > l.tops[k]) l.tops[k] = y;
  }
  // Which way the land falls: it is seen best from there.
  const fall = [0, 0]; for (let v = -HALF; v < HALF; v += 2) for (let u = -HALF; u < HALF; u += 2) { let y = high; while (y > low && (!cell[at(u, y, v)] || table.blocks[cell[at(u, y, v)]].open || /wood|lea[fv]|petal|cap|needle/.test(table.blocks[cell[at(u, y, v)]].name))) y--; fall[0] -= y * u; fall[1] -= y * v }
  // Ore remembers which rock it lies in by number, so that rock's picture has to be there as well.
  const hosts = table.hosts.map(l.place), order = l.tops.map((t, k) => k).filter(k => l.tops[k] >= 0).sort((a, b) => far(a) - far(b));
  function far(k) { return Math.hypot((cx0 + k % SIDE) * 16 + 8 - x0, (cz0 + (k / SIDE | 0)) * 16 + 8 - z0) }
  land = l; const made = performance.now() - t0;
  postMessage({ turn: mine, name, seed, camp, half: HALF, tall: TALL, cells: cell, low, high, hosts, face: Math.atan2(fall[0], fall[1]), chunks: order.length, made }, [cell.buffer]);
  for (const k of order) { mesh(l, k); await new Promise(r => { late.push(r); bell.port2.postMessage(0) }); if (mine !== turn) return }
  postMessage({ turn: mine, whole: true, ms: performance.now() - t0 });
}
const late = [], bell = new MessageChannel(); bell.port1.onmessage = () => late.shift()?.();

function put(list) {
  const l = land; if (!l) return; const near = new Set(), wide = new Set();
  for (const [u, y, v, b] of list) {
    const x = l.camp[0] + u, z = l.camp[2] + v, k = slot(l, x, z); if (k < 0 || y < 0 || y >= TALL) continue;
    l.cells[k][inner(x, y, z)] = b; if (b && y > l.tops[k]) l.tops[k] = y;
    // Light carries thirteen blocks; the chunks a block touches come first, those it only lights after.
    for (const [r, set] of [[1, near], [13, wide]]) for (const dz of [-r, 0, r]) for (const dx of [-r, 0, r]) { const j = slot(l, x + dx, z + dz); if (j >= 0 && l.tops[j] >= 0) set.add(j) }
  }
  for (const k of near) { mesh(l, k); wide.delete(k); lag.delete(k) }
  for (const k of wide) lag.add(k);
  if (!lagging) catchUp(l);
}
// Several blocks in quick succession light the same chunks: each is done once.
const lag = new Set(); let lagging = false;
async function catchUp(l) { lagging = true; while (lag.size && l === land) { await new Promise(r => { late.push(r); bell.port2.postMessage(0) }); const k = lag.values().next().value; lag.delete(k); if (k !== undefined && l === land) mesh(l, k) } lag.clear(); lagging = false }

onmessage = m => { if (m.data.grow !== undefined) grow(m.data.grow).catch(err => postMessage({ broken: String(err) })); else if (m.data.put) put(m.data.put) };
