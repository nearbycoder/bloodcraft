// The game's folder between visits. Emscripten keeps it in memory; what the player made is copied to the browser's storage
// (IndexedDB) whenever something changed, and put back before the game starts. What the game brings along is not stored.
const NAME = "bloodcraft", HOME = "/game/";
let db = null, shipped = new Set(), kept = new Map(), under = null, again = false;

const done = r => new Promise((ok, no) => { r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
export async function open() {
  const r = indexedDB.open(NAME, 1); r.onupgradeneeded = () => r.result.createObjectStore("files"); db = await done(r);
  // Another tab with a newer page may want to change it.
  db.onversionchange = () => db.close();
}
export async function load(FS) {
  if (!db) return;
  const s = db.transaction("files").objectStore("files"), [names, files] = await Promise.all([done(s.getAllKeys()), done(s.getAll())]);
  names.forEach((name, i) => { put(FS, name, files[i].bytes, files[i].time); kept.set(name, `${files[i].time} ${files[i].bytes.length}`); });
}
export function put(FS, name, bytes, time) {
  const at = HOME + name; FS.mkdirTree(at.slice(0, at.lastIndexOf("/"))); FS.writeFile(at, bytes, { canOwn: true }); if (time) FS.utime(at, time, time);
}
export const ship = (FS, name, bytes) => { shipped.add(name); put(FS, name, bytes, 0); };

// How often anything was changed in the folder, by whichever way: Blood writes there and so does the C beside it.
export let changes = 0;
export function watch(FS) {
  for (const n of ["write", "truncate", "rename", "unlink", "mkdir", "rmdir"]) {
    const f = FS[n]; FS[n] = (...a) => { if (n !== "write" || a[0].path?.startsWith(HOME)) changes++; return f.apply(FS, a); };
  }
}

function walk(FS, dir, out) {
  for (const n of FS.readdir(HOME + dir)) {
    if (n === "." || n === ".." || (!dir && (n === "tmp" || n === "arrivals"))) continue;
    const name = dir + n, s = FS.stat(HOME + name);
    if (FS.isDir(s.mode)) walk(FS, name + "/", out);
    else if (FS.isFile(s.mode) && !shipped.has(name) && !/\.(new|sock|lock)$/.test(n)) out.set(name, [s.mtime.getTime(), s.size]);
  }
}
// Everything that changed, in one go: either all of it is stored or none.
async function copy(FS) {
  const now = new Map(); walk(FS, "", now); const t = [];
  for (const [name, [time, size]] of now) if (kept.get(name) !== `${time} ${size}`) t.push([name, { time, bytes: FS.readFile(HOME + name) }]);
  const gone = [...kept.keys()].filter(n => !now.has(n)); if (!t.length && !gone.length) return;
  const w = db.transaction("files", "readwrite", { durability: "strict" }), s = w.objectStore("files");
  for (const [name, f] of t) s.put(f, name);
  for (const n of gone) s.delete(n);
  await new Promise((ok, no) => { w.oncomplete = ok; w.onabort = w.onerror = () => no(w.error); });
  for (const [name, f] of t) kept.set(name, `${f.time} ${f.bytes.length}`);
  for (const n of gone) kept.delete(n);
}
// One copy at a time; what changes meanwhile goes with the next.
export function keep(FS) {
  if (!db) return Promise.resolve();
  if (under) { again = true; return under; }
  return under = (async () => { do { again = false; await copy(FS); } while (again); })().finally(() => { under = null; });
}
