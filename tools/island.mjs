// Runs site/live/land.wasm without a browser, for tools/island.
import fs from "fs";
const [what, ...words] = process.argv.slice(2), root = new URL("..", import.meta.url), C = 32768;
const e = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(new URL("site/live/land.wasm", root))), {}).exports; e.__wasm_call_ctors?.();
const take = n => e.blood_alloc(n, 16) >>> 0, sum = v => { let h = 2166136261; for (const b of v) h = Math.imul(h ^ b, 16777619) >>> 0; return h };
const room = take(C * 36), out = take(4e6), n4 = take(16), w = take(4096), u32 = (at, n) => new Uint32Array(e.memory.buffer, at, n);
const size = e.isle_table(w, 0), at = take(size); e.isle_table(at, size);
const rows = new TextDecoder().decode(new Uint8Array(e.memory.buffer, at, size)).trim().split("\n").map(l => l.split(" ")), blocks = rows.filter(r => r[0] === "b"), pics = rows.filter(r => r[0] === "p");
const camp = seed => { e.isle_camp(seed, n4, 3); return [...new Int32Array(e.memory.buffer, n4, 3)] };

// Every block that lies within sight of the start of some worlds, with how many worlds have it.
function survey(count) {
  const seen = new Map();
  for (let s = 1; s <= count; s++) {
    const seed = s * 7919, [x, , z] = camp(seed), here = new Set();
    for (let cz = z - 28 >> 4; cz <= z + 28 >> 4; cz++) for (let cx = x - 28 >> 4; cx <= x + 28 >> 4; cx++) { e.isle_chunk(seed, cx, cz, room, C); for (const c of u32(room, C)) here.add(c & 65535) }
    for (const b of here) seen.set(b, (seen.get(b) || 0) + 1);
  }
  return [...seen].sort((a, b) => b[1] - a[1] || a[0] - b[0]).map(q => q[0]);
}
if (what === "version") console.log(rows.find(r => r[0] === "v")[1]);
const wears = b => blocks[b].slice(4, 7).map(Number);

if (what === "sums") for (const word of words) {
  const b = new TextEncoder().encode(word); new Uint8Array(e.memory.buffer, w, b.length).set(b);
  const seed = e.isle_seed(w, b.length), p = camp(seed), cx = p[0] >> 4, cz = p[2] >> 4, line = [`${word}|${seed}`, ...p];
  for (let k = 0; k < 9; k++) { e.isle_chunk(seed, cx + k % 3 - 1, cz + (k / 3 | 0) - 1, room + k * C * 4, C); line.push(sum(u32(room + k * C * 4, C))) }
  e.isle_mesh(room, C * 9, 511, 128, cx, cz, out, 1e6, n4, 4);
  const n = [...u32(n4, 4)]; console.log([...line, ...n, sum(u32(out, n.reduce((a, b) => a + b)))].join(" "));
} else if (what === "order") {
  const hand = words.flatMap(n => wears(blocks.findIndex(b => b[1] === n))), found = survey(150);
  // Pictures of a crop's stages follow its own, so the rest come in the order of the table.
  console.log(JSON.stringify([...new Set([...hand, ...found.flatMap(wears), ...pics.keys()])]));
} else if (what === "lost") {
  const list = JSON.parse(fs.readFileSync(new URL("site/live/pictures.json", root))).at;
  console.log(JSON.stringify(survey(40).filter(b => blocks[b][2] !== "air" && wears(b).some(p => list[pics[p][1]] === undefined)).map(b => blocks[b][1])));
}
