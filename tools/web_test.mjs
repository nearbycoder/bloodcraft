// The game in a browser as people use it. `tools/web check` runs all of it, `node tools/web_test.mjs chrome|firefox PART` one part:
// visits (a world is made, played and found again by the browser's next start), hands (real clicks and keys, the mouse caught and
// let go, a forgetful graphics chip), without (what the page says when something is missing). Hidden, with an end to every wait.
// Pictures of what it saw: .build/web/seen-*.png. SOFT=1 draws in software, PLAY names other scripts for visits, SLOW=6 makes Chrome's processor that much slower. Needs Node and the browser, no packages.
import { spawn } from "child_process"; import fs from "fs"; import path from "path"; import net from "net";
const [kind, part, W = 1280, H = 720] = process.argv.slice(2), soft = !!process.env.SOFT, slow = soft ? 6 : 1, wait = ms => new Promise(r => setTimeout(r, ms));
const SEEN = ".build/web/seen"; fs.mkdirSync(".build/web", { recursive: true });
const free = () => new Promise(ok => { const s = net.createServer().listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => ok(port)); }); });
const port = await free(), site = `http://127.0.0.1:${port}/play/`, shop = spawn("tools/web", ["try", String(port)], { stdio: ["ignore", "pipe", "inherit"], env: { ...process.env, PYTHONUNBUFFERED: "1" } });
await new Promise((ok, no) => { shop.stdout.once("data", ok); shop.once("exit", () => no(new Error("tools/web try did not start"))); });
// What the game writes while it tries what a chip can do, and what a browser says about that.
// A chip that has to be painted on the long way round says so, and that is a mistake here: see ha_check in game/native/art.c.
const usual = /^painting(?!: way [^0]|: way 0, moving by way [^0]|: nothing)|deprecated|^drawing with|^room for/;
const profile = fs.mkdtempSync(path.resolve(".build/web/profile-")), opened = new Set();
const last = (p, ms) => Promise.race([p, wait(ms).then(() => { throw new Error("the page does not answer"); })]);

function common(b) {
  const lines = [], errors = [], heard = (text, bad) => { text = String(text); if (usual.test(text) || kind === "firefox" && /not focused/.test(text)) return; (bad || /^painting/.test(text) ? errors : lines).push(text); };
  const until = async (x, ms = 25000) => { const t = Date.now(); while (Date.now() - t < ms * slow) { if (await b.js(x).catch(() => 0)) return Date.now() - t; await wait(80); } throw new Error(`never: ${x} ${errors.join(" | ").slice(0, 600)}`); };
  return Object.assign(b, { lines, errors, heard, until, up: () => until("document.getElementById('cover').hidden", 30000), over: ms => until("!document.getElementById('ways').hidden", ms) });
}

async function chrome({ extra = [] } = {}) {
  const p = spawn("nice", ["google-chrome-stable", "--headless=new", "--remote-debugging-pipe", "--no-first-run", "--mute-audio", `--user-data-dir=${profile}/chrome`, `--window-size=${W},${H}`, ...(soft ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] : ["--use-angle=gl-egl", "--ignore-gpu-blocklist", "--enable-gpu"]), ...extra, "about:blank"], { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] });
  let id = 0, buf = ""; const calls = new Map(), tabs = new Map();
  p.stdio[4].on("data", d => { buf += d; let i; while ((i = buf.indexOf("\0")) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1); const c = calls.get(m.id); if (c) { calls.delete(m.id); m.error ? c[1](new Error(JSON.stringify(m.error))) : c[0](m.result); } else tabs.get(m.sessionId)?.(m); } });
  const raw = (method, params = {}, sessionId) => new Promise((ok, no) => { calls.set(++id, [ok, no]); p.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + "\0"); });
  const tab = async () => {
    const { targetId } = await raw("Target.createTarget", { url: "about:blank" }), { sessionId } = await raw("Target.attachToTarget", { targetId, flatten: true }), send = (m, q) => raw(m, q, sessionId);
    const M = (type, o = {}) => send("Input.dispatchMouseEvent", { type, x: b.x, y: b.y, ...o });
    const b = common({
      x: 0, y: 0, send, tab,
      js: async s => { const r = await last(send("Runtime.evaluate", { expression: s, awaitPromise: true, returnByValue: true }), 12000 * slow); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; },
      go: url => send("Page.navigate", { url }), before: source => send("Page.addScriptToEvaluateOnNewDocument", { source }),
      shot: async n => fs.writeFileSync(`${SEEN}-${kind}-${n}.png`, Buffer.from((await last(send("Page.captureScreenshot", { format: "png" }), 20000 * slow)).data, "base64")),
      move: async (x, y) => { b.x = x; b.y = y; await M("mouseMoved"); }, down: () => M("mousePressed", { button: "left", clickCount: 1 }), up_: () => M("mouseReleased", { button: "left", clickCount: 1 }),
      press: k => send("Input.dispatchKeyEvent", { type: "keyDown", code: k.code, key: k.key, windowsVirtualKeyCode: k.vk }), release: k => send("Input.dispatchKeyEvent", { type: "keyUp", code: k.code, key: k.key, windowsVirtualKeyCode: k.vk }),
      front: () => send("Page.bringToFront"),
    });
    tabs.set(sessionId, m => {
      if (m.method === "Runtime.exceptionThrown") b.heard(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text, 1);
      if (m.method === "Runtime.consoleAPICalled") b.heard(m.params.args.map(a => a.value ?? a.description).join(" "), m.params.type === "error");
      if (m.method === "Log.entryAdded" && m.params.entry.level === "error") b.heard(m.params.entry.text + " " + (m.params.entry.url || ""), 1);
      if (m.method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", { accept: true });
    });
    for (const m of ["Runtime", "Page", "Log"]) await send(m + ".enable");
    await send("Emulation.setFocusEmulationEnabled", { enabled: true }); await send("Emulation.setDeviceMetricsOverride", { width: +W, height: +H, deviceScaleFactor: 1, mobile: false });
    if (process.env.SLOW) await send("Emulation.setCPUThrottlingRate", { rate: +process.env.SLOW });
    b.close = async () => { await Promise.race([raw("Browser.close").catch(() => {}), wait(3000)]); await gone(p, 5000); opened.delete(b); };
    opened.add(b); return b;
  };
  return tab();
}

const gone = (p, ms) => new Promise(ok => { if (p.exitCode !== null) return ok(); const t = setTimeout(() => { try { process.kill(-p.pid, "SIGKILL"); } catch { p.kill("SIGKILL"); } ok(); }, ms); p.once("exit", () => { clearTimeout(t); ok(); }); });

// Without a display Firefox finds no way to draw in three dimensions. This one is of its own: nobody sees it, and it shares
// neither messages nor settings with the desktop of whoever runs this.
async function firefox({ prefs = [] } = {}) {
  const own = `${profile}/own`, dir = `${profile}/firefox`, name = path.basename(profile); fs.mkdirSync(own, { recursive: true }); fs.mkdirSync(dir, { recursive: true });
  const set = ['"browser.shell.checkDefaultBrowser",false', '"datareporting.policy.dataSubmissionEnabled",false', '"app.update.enabled",false', '"browser.aboutwelcome.enabled",false', '"media.volume_scale","0.0"', '"dom.disable_beforeunload",true', '"webgl.disable-fail-if-major-performance-caveat",true', ...prefs];
  fs.writeFileSync(`${dir}/user.js`, set.map(q => `user_pref(${q});\n`).join(""));
  const env = { ...process.env, HOME: own, XDG_CONFIG_HOME: own, XDG_CACHE_HOME: own, XDG_DATA_HOME: own, MOZ_ENABLE_WAYLAND: "1", GDK_BACKEND: "wayland" }; delete env.DISPLAY; delete env.WAYLAND_DISPLAY; if (soft) env.LIBGL_ALWAYS_SOFTWARE = "1";
  const p = spawn("nice", ["dbus-run-session", "--", "kwin_wayland", "--virtual", "--no-lockscreen", "--no-global-shortcuts", "--width", String(W), "--height", String(H), "--socket", name, "--exit-with-session", `firefox --no-remote --profile ${dir} --remote-debugging-port=0 --kiosk about:blank`], { stdio: ["ignore", "ignore", "pipe"], env, detached: true });
  const at = await new Promise((ok, no) => { let t = ""; p.stderr.on("data", d => { t += d; const m = /BiDi listening on (ws:\S+)/.exec(t); if (m) ok(m[1]); }); setTimeout(() => no(new Error("Firefox did not start: " + t.slice(-400))), 20000 * slow); });
  const s = new WebSocket(at + "/session"), calls = new Map(), tabs = new Map(); let id = 0; await new Promise((ok, no) => { s.onopen = ok; s.onerror = () => no(new Error("Firefox takes no orders")); });
  s.onmessage = e => { const m = JSON.parse(e.data), c = calls.get(m.id); if (c) { calls.delete(m.id); m.type === "error" ? c[1](new Error(m.error + " " + m.message)) : c[0](m.result); } else if (m.method === "log.entryAdded") tabs.get(m.params.source.context)?.heard(m.params.text, m.params.level === "error"); };
  const send = (method, params = {}) => new Promise((ok, no) => { calls.set(++id, [ok, no]); s.send(JSON.stringify({ id, method, params })); });
  await send("session.new", { capabilities: {} }); await send("session.subscribe", { events: ["log.entryAdded"] });
  const wrap = async context => {
    const act = a => send("input.performActions", { context, actions: [a] }), M = a => act({ type: "pointer", id: "m", parameters: { pointerType: "mouse" }, actions: [a] }), K = a => act({ type: "key", id: "k", actions: [a] });
    const b = common({
      send, tab: async () => wrap((await send("browsingContext.create", { type: "tab" })).context),
      js: async x => { const r = await last(send("script.evaluate", { expression: `(async()=>JSON.stringify(await (${x})??null))()`, awaitPromise: true, target: { context } }), 12000 * slow); if (r.type === "exception") throw new Error(r.exceptionDetails.text); return JSON.parse(r.result.value); },
      go: url => send("browsingContext.navigate", { context, url, wait: "none" }), before: f => send("script.addPreloadScript", { functionDeclaration: `()=>{${f}}`, contexts: [context] }),
      shot: async n => fs.writeFileSync(`${SEEN}-${kind}-${n}.png`, Buffer.from((await last(send("browsingContext.captureScreenshot", { context }), 20000 * slow)).data, "base64")),
      move: (x, y) => M({ type: "pointerMove", x, y }), down: () => M({ type: "pointerDown", button: 0 }), up_: () => M({ type: "pointerUp", button: 0 }),
      press: k => K({ type: "keyDown", value: k.bidi || k.key }), release: k => K({ type: "keyUp", value: k.bidi || k.key }),
      front: () => send("browsingContext.activate", { context }),
      close: async () => { await Promise.race([send("browser.close").catch(() => {}), wait(3000)]); await gone(p, 6000); try { process.kill(-p.pid); } catch { } opened.delete(b); },
    });
    tabs.set(context, b); opened.add(b); return b;
  };
  return wrap((await send("browsingContext.getTree")).contexts[0].context);
}

const open = o => (kind === "firefox" ? firefox : chrome)(o);
let bad = 0; const see = (t, v, more = "") => { if (!v) bad++; console.log(v ? "ok  " : "BAD ", `${kind}, ${part}:`, t, more); };
const KEYS = { s: { code: "KeyS", key: "s", vk: 83 }, e: { code: "KeyE", key: "e", vk: 69 }, esc: { code: "Escape", key: "Escape", vk: 27, bidi: "\uE00C" } };
const tap = async (b, k, ms = 80) => { await b.press(KEYS[k]); await wait(ms); await b.release(KEYS[k]); };
const click = async (b, x, y) => { await b.move(x, y); await wait(120); await b.down(); await wait(90); await b.up_(); };
const kept = b => b.js(`new Promise((go,no)=>{const d=indexedDB.open('bloodcraft');d.onerror=no;d.onsuccess=()=>{const q=d.result.transaction('files').objectStore('files').getAllKeys();q.onsuccess=()=>{d.result.close();go(q.result)}}})`);

// Lays a play script into the page's own storage, where the game finds it like any other file.
async function plays(b, file, more = "") {
  await b.go(site + "play.css"); await wait(500 * slow);
  await b.js(`new Promise((ok,no)=>{const r=indexedDB.open('bloodcraft',1);r.onupgradeneeded=()=>r.result.createObjectStore('files');r.onerror=no;r.onsuccess=()=>{const t=r.result.transaction('files','readwrite');t.objectStore('files').put({time:1e12,bytes:new TextEncoder().encode(${JSON.stringify(fs.readFileSync(file, "utf8"))})},'check.play');t.oncomplete=()=>{r.result.close();ok(1)}}})`);
  await b.go(`${site}?anyway=1&options=${encodeURIComponent(`${/world_file/.test(file) ? "--menu" : "--world check --seed hello --creative"} --shown --script check.play ${more}`)}`);
  // No browser picks a file by itself. What the game hands out is given back to it here, after something that is no world.
  if (/world_file/.test(file)) await b.until("!!globalThis.Module?.handOut").then(() => b.js("(()=>{const out=Module.handOut;Module.handOut=(p,n)=>{const w=new File([Module.FS.readFile(p)],n),x=new File(['a letter'],'letter.txt');out(p,n);setTimeout(()=>Module.arrive([x]),1500);setTimeout(()=>Module.arrive([w]),4000)}})()"));
  await wait(500); await b.up().catch(async e => { throw new Error(e.message + " " + await b.js("document.getElementById('said').textContent+' '+document.getElementById('more').textContent").catch(q => q.message) + b.lines.slice(-3)); }); await b.over(60000).catch(async e => { await b.shot("stuck").catch(() => {}); throw e; });
  const said = await b.js("document.getElementById('said').textContent"), done = b.lines.filter(l => /^script: ok/.test(l)).length, wrong = b.lines.filter(l => /FAIL/.test(l));
  see(path.basename(file), said === "Until next time." && !wrong.length && done, `${done} steps held${wrong.length ? "; " + wrong.join("; ") : ""}`);
  const t = b.lines.find(l => /^time: /.test(l)); if (t) console.log("     ", t.replace(/, land lacking.*/, ""));
}

const PARTS = {
  async visits() {
    for (const f of process.env.PLAY?.split(" ") ?? ["tests/web/first_visit.play", "tests/web/second_visit.play", "tests/web/world_file.play"]) {
      const sent = async () => +await (await fetch(new URL("/sent", site))).text(), was = await sent(), b = await open(); await plays(b, f); const got = await sent() - was;
      if (/second_visit/.test(f)) see("the second time the game comes from the browser's own store", got < 100000, `${got} bytes fetched`);
      see("nothing went wrong unseen", !b.errors.length, b.errors.join(" | ").slice(0, 500)); await b.close();
    }
  },
  async hands() {
    const b = await open(); await b.front(); await b.go(site); await wait(300); await b.up(); await wait(1500 * slow);
    await click(b, 209, 175); await wait(1500 * slow); await b.shot("new"); await click(b, 520, 637);
    await b.until("!!document.pointerLockElement", 12000).catch(() => {}); // Its hidden display has no pointer that could be held, and asking for one with force ends Firefox.
    if (kind === "firefox") console.log(`     firefox, ${part}: not tried: whether it holds the mouse`); else see("a new world opens and holds the mouse", await b.js("!!document.pointerLockElement")); await wait(3000 * slow); await b.shot("world");
    await tap(b, "s", 700); await b.move(660, 380); await b.js("document.exitPointerLock()"); await wait(800 * slow); await b.shot("rests");
    await wait(1500); const files = await kept(b); see("the world is in the browser's storage", files.some(f => /^worlds\/.*\.blood-world$/.test(f)), files.filter(f => /^worlds/.test(f)).join(" "));
    await b.js("Module.canvas.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()"); await wait(1200); await b.up().then(() => see("a chip that forgets everything: the page starts again", true), e => see("a chip that forgets everything: the page starts again", false, e.message)); await wait(1500 * slow); await b.shot("again");
    see("nothing went wrong unseen", !b.errors.length, b.errors.join(" | ").slice(0, 500)); await b.close();
  },
  // A finger walks, a controller walks, and the page is turned, made small and dense. The controller is made up in the page.
  async feel() {
    const b = await open(), at = n => { const t = Date.now(); return (async () => { while (b.lines.filter(l => /^script: ok expect at = 8 12/.test(l)).length < n) { if (Date.now() - t > 40000) throw new Error("the script stands still: " + b.lines.slice(-3).join(" | ")); await wait(80); } })(); };
    const walked = async n => { for (let i = 0; i < 100; i++) { if (b.lines.filter(l => /^script: ok until 15 not at/.test(l)).length >= n) return true; await wait(80); } return false; };
    await b.before("(()=>{const p={id:'Made up (STANDARD GAMEPAD Vendor: 045e Product: 02ea)',index:0,connected:true,mapping:'standard',timestamp:1,axes:[0,0,0,0],buttons:Array.from({length:17},()=>({pressed:false,touched:false,value:0}))};let on=0;navigator.getGamepads=()=>on?[p]:[];self.pad={plug(){on=1;const e=new Event('gamepadconnected');e.gamepad=p;dispatchEvent(e)},lean(x,y){p.axes[0]=x;p.axes[1]=y;p.timestamp=performance.now()}}})()");
    const over = plays(b, "tests/web/feel.play"), T = (type, x, y) => b.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y, id: 1 }] }); over.catch(() => {});
    await at(1); await T("touchStart", 200, 520); for (let i = 1; i <= 10; i++) { await T("touchMove", 200, 520 - i * 9); await wait(30); } const f = await walked(1); await b.shot("finger"); await T("touchEnd"); see("a finger walks", f);
    await at(2); await b.js("pad.plug()"); await wait(500); await b.js("pad.lean(0,-1)"); const c = await walked(2); await b.shot("controller"); await b.js("pad.lean(0,0)"); see("a controller walks", c);
    for (const [w, h, k] of [[412, 915, 2.6], [1000, 420, 1], [1280, 720, 1]]) {
      await b.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: k, mobile: false }); await wait(1200); await b.shot(`${w}x${h}`);
      const [x, y] = await b.js("[Module.canvas.width,Module.canvas.height]"); see(`drawn ${Math.round(w * k)} by ${Math.round(h * k)}`, Math.abs(x - w * k) < 2 && Math.abs(y - h * k) < 2, `${x} by ${y}`);
    }
    // Behind another tab: saved at once, no more pictures, and on it goes.
    await b.js("(()=>{const f=Module.frame;self.drawn=0;Module.frame=(...a)=>{drawn++;return f(...a)};self.away=v=>{Object.defineProperty(document,'hidden',{get:()=>v,configurable:true});Object.defineProperty(document,'visibilityState',{get:()=>v?'hidden':'visible',configurable:true});document.dispatchEvent(new Event('visibilitychange'))}})()");
    const saved = () => b.js("new Promise((go,no)=>{const d=indexedDB.open('bloodcraft');d.onerror=no;d.onsuccess=()=>{const q=d.result.transaction('files').objectStore('files').get('worlds/check.blood-world');q.onsuccess=()=>{d.result.close();go(q.result?.time||0)}}})");
    const from = Date.now(); await b.js("away(true)"); let s = 0; while (s < from - 1000 && Date.now() - from < 15000) { await wait(100); s = await saved(); }
    see("a tab at the back has saved", s >= from - 1000, `${Date.now() - from} ms after`); await b.js("drawn=0"); await wait(1000); const n = await b.js("drawn");
    await b.js("away(false);drawn=0"); await wait(1000); const m = await b.js("drawn"); see("and rests until it is in front again", n < 10 && m > 20, `${n} turns a second behind, ${m} in front`);
    await b.js("(()=>{self.room=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=()=>{throw new DOMException('full','QuotaExceededError')};Module.FS.writeFile('/game/note','1')})()");
    const told = await b.until("!document.getElementById('unkept').hidden", 8000).catch(() => 0); await b.shot("full"); await b.js("IDBObjectStore.prototype.put=room");
    see("a full storage is said, and taken back once there is room", told && await b.until("document.getElementById('unkept').hidden", 12000).catch(() => 0));
    see("nothing went wrong unseen", !b.errors.length, b.errors.join(" | ").slice(0, 500)); await b.close();
  },
  // Drawn by the processor nobody can play, but it can be seen to start: for a machine without a graphics chip.
  async starts() {
    const b = await open(); await b.go(site); await b.over(20000).catch(() => {}); const v = await b.js("document.getElementById('said').textContent"); see("without a graphics chip it says so", /without the graphics chip/.test(v), v);
    // Hold back the workers' module until the rest of the game is ready. Previously the first land request
    // was mistaken for the module when this download came last.
    await b.before(`(() => {
      const get = window.fetch, wait = new Promise(go => { window.sendLand = go; });
      window.fetch = async (url, ...args) => { if (String(url).startsWith("hand.wasm")) await wait; return get(url, ...args); };
    })()`);
    await b.go(site + "?anyway=1");
    await b.until("globalThis.Module?.ENV?.BLOODCRAFT_OPTIONS !== undefined");
    see("the game waits for the workers' module", await b.js("document.getElementById('said').textContent !== 'Starting'"));
    await b.js("window.sendLand()"); await b.up(); await b.until("Module.answers.length === 0 && performance.now() > 15000", 10000); await b.shot("starts");
    const files = await kept(b); see("and starts all the same", files.length > 0, files.join(" ").slice(0, 200)); see("nothing went wrong unseen", !b.errors.length, b.errors.join(" | ").slice(0, 500)); await b.close();
  },
  async without() {
    const says = async (t, want, o, pre) => { const b = await open(o); if (pre) await b.before(pre); await b.go(site); await b.over(20000).catch(() => {}); const v = await b.js("document.getElementById('said').textContent").catch(e => e.message); see(t, want.test(v), v); await b.shot("without"); return b; };
    await (await says("no WebGL 2", /WebGL 2/, {}, "HTMLCanvasElement.prototype.getContext=()=>null")).close();
    await (await says("no WebAssembly", /too old/, {}, "delete globalThis.WebAssembly")).close();
    const a = await open(), on = site + (soft ? "?anyway=1" : ""); await a.go(on); await wait(300); await a.up(); const b = await a.tab(); await b.go(on); await b.over(15000).catch(() => {});
    const v = await b.js("document.getElementById('said').textContent"); see("a second tab", /another tab/.test(v), v); await a.close();
  },
};
const end = setTimeout(() => { console.log(`BAD  ${kind}, ${part}: not done in time`); done(1); }, 100000 * slow);
async function done(r) { clearTimeout(end); for (const b of [...opened]) await b.close().catch(() => {}); shop.kill(); fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); process.exit(r); }
for (const s of ["SIGINT", "SIGTERM"]) process.on(s, () => done(1));
try { await PARTS[part](); } catch (e) { see(e.message, false); }
await done(bad ? 1 : 0);
