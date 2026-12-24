// One of the workers that make land: hand.wasm, the small half of the game, and a queue of letters for it. The first letter
// is hand.wasm itself, which the page fetched once for all of them.
const waiting = [], v = location.search; let ready = null, code = null;
const next = go => { Module.now = waiting.shift(); go(Module.now.byteLength >> 2); };
self.Module = {
  instantiateWasm(imports, done) { WebAssembly.instantiate(code, imports).then(i => done(i, code)); return {}; },
  letter: () => new Promise(go => { if (waiting.length) next(go); else ready = go; }),
  onRuntimeInitialized() { Module._hw_hand(); },
};
// What goes wrong between two letters does so inside a promise, of which the page would hear nothing.
onunhandledrejection = e => { setTimeout(() => { throw e.reason; }); };
onmessage = e => {
  if (!code) { code = e.data; importScripts("hand.js" + v); return; }
  waiting.push(e.data); if (ready) { const go = ready; ready = null; next(go); }
};
