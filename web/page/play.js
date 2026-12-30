// The page around the game: fetches it, gives it a folder that lasts, starts it, and says plainly when something can't be.
// The game itself is game.wasm; see docs/WEB.md.
const v = new URL(import.meta.url).search; // which version of the page this is, so that a browser never mixes two
const store = await import("./store.js" + v);
const $ = id => document.getElementById(id), canvas = $("canvas"), asked = new URLSearchParams(location.search);
const say = (text, more) => { $("said").textContent = text; if (more !== undefined) { $("more").textContent = more; $("more").hidden = !more; } };
let over = false;
// The end of it, for whatever reason, with a way on.
function stop(text, more, again = "Open the game") {
  if (over) return; over = true; onbeforeunload = null; document.exitPointerLock?.();
  $("cover").hidden = false; $("hint").hidden = true; $("bar").hidden = true; $("ways").hidden = false; $("again").hidden = !again; $("again").textContent = again; say(text, more); $("again").focus();
}
$("again").onclick = () => location.reload();

// What it can't do without. A context is asked for on a canvas of its own, since the game wants its canvas untouched.
let crawls = false;
function lacks() {
  if (typeof WebAssembly !== "object" || typeof DecompressionStream !== "function" || typeof Worker !== "function") return "This browser is too old for the game.";
  const c = document.createElement("canvas"), gl = c.getContext("webgl2");
  if (!gl) return "The game draws with WebGL 2, and this browser doesn't offer it here.";
  const small = gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS) < 16 || gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS) < 256;
  // Drawn by the processor a picture takes seconds: 2 to 3 where this was measured.
  const by = gl.getParameter(gl.getExtension("WEBGL_debug_renderer_info")?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
  crawls = /swiftshader|llvmpipe|softpipe|basic render|software/i.test(by);
  gl.getExtension("WEBGL_lose_context")?.loseContext();
  return small ? "The graphics here can't hold all the game's pictures." : "";
}

let total = 0, came = 0;
const step = n => { came += n; $("bar").value = Math.min(1, came / total); };
// Counts what arrives. Sizes are those of the files as unpacked, which `sizes` in the page's list names.
const counted = (r, name, size) => {
  if (!r.ok || !r.body) throw new Error(`${name} did not arrive (${r.status})`);
  return new Response(r.body.pipeThrough(new TransformStream({ transform(b, to) { step(b.length); to.enqueue(b); } })), { headers: { "Content-Type": name.endsWith(".wasm") ? "application/wasm" : "application/octet-stream" } });
};
const get = async name => counted(await fetch(name + v), name);
// How long the list is, the list (names and lengths), then the files one after another, all of it zipped.
async function unpack(r) {
  const b = new Uint8Array(await new Response(r.body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
  const n = new DataView(b.buffer).getUint32(0, true), list = JSON.parse(new TextDecoder().decode(b.subarray(4, 4 + n)));
  let at = 4 + n; return list.map(([name, size]) => [name, b.slice(at, at += size)]);
}

async function start() {
  const no = lacks();
  if (no) return stop(no, "The downloads on the website run without a browser, on Linux, Windows and Mac.", "");
  if (crawls && !asked.has("anyway")) {
    stop("This browser draws without the graphics chip.", "The game would take seconds for every picture. Look for hardware acceleration in the browser's settings, turn it on and start the browser again. If it is on already, the chip or its driver is one the browser doesn't trust.", "Try it anyway");
    $("again").onclick = () => { asked.set("anyway", 1); location.search = asked; }; return;
  }
  // Two games over one folder would write over each other's worlds.
  if (navigator.locks && !await new Promise(ok => navigator.locks.request("bloodcraft", { ifAvailable: true }, k => { ok(!!k); return k && new Promise(() => {}); })))
    return stop("The game is open in another tab.", "Only one at a time can keep your worlds. Close that one first.", "Try again");
  let lasts = true;
  // Browsers may clear what a page keeps when the disk is full, unless told that it matters. Firefox would ask the player, who
  // has seen nothing yet that could be worth keeping.
  if (!/Firefox/.test(navigator.userAgent)) navigator.storage?.persist?.().catch(() => {});
  try { await store.open(); } catch (e) { console.warn(e); lasts = false; $("more").textContent = "This browser keeps nothing for this page, perhaps because the window is private. What you build is gone once you close it."; }

  const sizes = await (await fetch("sizes.json" + v)).json(); total = Object.values(sizes).reduce((a, b) => a + b, 0);
  const wasm = get("game.wasm"), files = get("game.pack").then(unpack);
  // Land and meshes are made beside the game, by as many workers as leave it a core of its own and one for the browser.
  const code = WebAssembly.compileStreaming(get("hand.wasm")), answers = [];
  // One more reads the recordings.
  const heard = [], hire = told => {
    const w = new Worker("worker.js" + v);
    w.onmessage = e => { told(e.data); };
    w.onerror = e => stop("A part of the game stopped.", e.message || "It could not be started.");
    code.then(m => w.postMessage(m)); return w;
  };
  const hands = Array.from({ length: Math.min(6, Math.max(1, (navigator.hardwareConcurrency || 4) - 2)) }, (_, i) => hire(b => { answers.push([i, b]); })), reader = hire(b => { heard.push(b); });
  code.catch(e => stop("The game did not arrive whole.", e.message, "Try again"));

  // Files a player brings along, picked or dropped here. The game looks at them on its page of worlds.
  const songs = new Map(), arrive = async files => {
    for (const f of files) store.put(Module.FS, "arrivals/" + f.name.replace(/[/\\]/g, "_"), new Uint8Array(await f.arrayBuffer()), f.lastModified);
    Module.brought += files.length;
  };
  addEventListener("dragover", e => e.preventDefault());
  addEventListener("drop", e => { e.preventDefault(); if (e.dataTransfer.files.length) arrive([...e.dataTransfer.files]).catch(console.error); });
  let stored = 0, waits = 0, free = 0;
  // Full, most likely. It is tried again, and meanwhile the player has to know.
  const keep = () => store.keep(Module.FS).then(() => { $("unkept").hidden = true; }, e => { console.log(`not stored: ${e}`); $("unkept").hidden = false; stored = -1; waits = performance.now() + 5000; });
  globalThis.Module = {
    canvas, hands, answers, reader, heard, locateFile: f => f + v,
    print: t => console.log(t), printErr: t => console.log(t),
    instantiateWasm(imports, ready) {
      wasm.then(r => WebAssembly.instantiateStreaming(r, imports)).then(r => ready(r.instance, r.module)).catch(e => stop("The game did not arrive whole.", e.message, "Try again"));
      return {};
    },
    preRun: [m => {
      m.addRunDependency("folder");
      (async () => {
        for (const [name, bytes] of await files) store.ship(m.FS, name, bytes);
        await store.load(m.FS); store.watch(m.FS);
        m.ENV.BLOODCRAFT_OPTIONS = asked.get("options") ?? sessionStorage.getItem("again") ?? ""; sessionStorage.removeItem("again");
        for (const [k, w] of asked) if (/^BLOODCRAFT_[A-Z_]+$/.test(k)) m.ENV[k] = w;
        await code; // Each worker must get its module before the game sends it work.
        $("bar").value = 1; say("Starting"); setTimeout(() => m.removeRunDependency("folder"), 30); // so that this can be seen
      })().catch(e => stop("The game did not arrive whole.", e.message, "Try again"));
    }],
    onAbort: why => stop("The game stopped.", `Something went wrong inside it: ${why}. Your world is as it was last saved, at most a minute ago.`),
    // Once a picture, from web.c. `wants` is whether the game holds the mouse.
    frame(wants) {
      if (!$("cover").hidden && !over) { $("cover").hidden = true; canvas.focus(); }
      if (store.changes !== stored && (document.hidden || performance.now() > waits)) { stored = store.changes; waits = performance.now() + 1000; keep(); }
      const lost = wants && !document.pointerLockElement && Module.moused; free = lost ? free + 1 : 0; $("hint").hidden = free < 20;
    },
    // The graphics chip forgot everything, or was taken away. Everything is saved by now; a new page draws it anew.
    async anew() { await keep(); sessionStorage.setItem("again", Module.ENV.BLOODCRAFT_OPTIONS); onbeforeunload = null; location.reload(); },
    async ended(code) { await keep(); stop(code ? "The game could not go on." : "Until next time.", lasts ? "Your worlds are kept in this browser. Clearing the data of this site removes them." : "", "Open it again"); },
    // Music comes when it is first wanted: 0 on its way, 1 here, -1 if it can't be had now. After a minute it is tried again.
    bring(path) {
      const name = path.slice(path.lastIndexOf("/") + 1);
      if (!songs.has(name)) {
        songs.set(name, 0);
        fetch("music/" + name + v).then(async r => { if (!r.ok) throw r.status; store.ship(Module.FS, "audio/music/" + name, new Uint8Array(await r.arrayBuffer())); songs.set(name, 1); })
          .catch(e => { console.log(`no ${name}: ${e}`); songs.set(name, -1); setTimeout(() => songs.delete(name), 60000); });
      }
      return songs.get(name);
    },
    handOut(path, name) {
      const a = document.createElement("a"), url = URL.createObjectURL(new Blob([Module.FS.readFile(path)], { type: "application/octet-stream" }));
      a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 60000);
    },
    askFile() { const i = document.createElement("input"); i.type = "file"; i.multiple = true; i.onchange = () => arrive([...i.files]).catch(console.error); i.click(); },
    arrive, brought: 0, lost: 0, moused: false,
  };
  addEventListener("pointermove", e => { Module.moused = e.pointerType === "mouse"; }, { passive: true });
  addEventListener("contextmenu", e => e.preventDefault());
  canvas.addEventListener("webglcontextlost", e => { e.preventDefault(); Module.lost = 1; });
  // Ctrl and W together close a tab, and people walk with one and sneak with the other.
  onbeforeunload = e => { if (!$("cover").hidden) return; e.preventDefault(); };
  onunhandledrejection = e => { if (e.reason instanceof WebAssembly.RuntimeError) stop("The game stopped.", `Something went wrong inside it: ${e.reason.message}. Your world is as it was last saved, at most a minute ago.`); };
  const s = document.createElement("script"); s.src = "game.js" + v; s.onerror = () => stop("The game did not arrive whole.", "", "Try again"); document.body.append(s);
}
start().catch(e => stop("The game could not start.", e.message, "Try again"));
