// Workers that share no memory with the game, as in a browser: see core/courier.blood. A letter to one of them and what it
// answers are plain numbers. On anything else there are threads, and nobody to write to.
#include "gl.h"
#include <stdlib.h>
// Whether this is the game in a browser. BLOODCRAFT_WEB=1 shows a computer the same menus.
int32_t hs_web(void) { return WEB || getenv("BLOODCRAFT_WEB"); }
#if WEB
#include <emscripten.h>
EM_JS(void, visit_js, (const uint8_t *p, size_t n), { open(new URL(UTF8ToString(p, n), location.href.split("?")[0]), "_blank", "noopener"); });
void hs_visit(const uint8_t *p, size_t n) { visit_js(p, n); }
EM_JS(int32_t, bring_js, (const uint8_t *p, size_t n), { return Module.bring(UTF8ToString(p, n)); });
int32_t hs_bring(const uint8_t *p, size_t n) { return bring_js(p, n); }
EM_JS(void, hand_out_js, (const uint8_t *p, size_t n, const uint8_t *q, size_t m), { Module.handOut(UTF8ToString(p, n), UTF8ToString(q, m)); });
void hs_hand_out(const uint8_t *p, size_t n, const uint8_t *q, size_t m) { hand_out_js(p, n, q, m); }
EM_JS(void, hs_ask_file, (void), { Module.askFile(); });
EM_JS(int32_t, hs_brought, (void), { const n = Module.brought; Module.brought = 0; return n; });
EM_JS(int32_t, hs_hands, (void), { return Module.hands ? Module.hands.length : 0; });
EM_JS(void, letter_js, (int32_t to, const uint32_t *p, size_t n), { const b = HEAPU32.slice(p >> 2, (p >> 2) + n).buffer; Module.hands[to].postMessage(b, [b]); });
EM_JS(int32_t, hs_answer_size, (void), { return Module.answers.length ? Module.answers[0][1].byteLength >> 2 : 0; });
EM_JS(int32_t, answer_js, (uint32_t *o), { const [from, b] = Module.answers.shift(); HEAPU32.set(new Uint32Array(b), o >> 2); return from; });
EM_JS(int32_t, hs_reader, (void), { return Module.reader ? 1 : 0; });
EM_JS(void, tell_js, (const uint32_t *p, size_t n, const uint8_t *q, size_t m), {
  let f = new Uint8Array(0); if (m) try { f = Module.FS.readFile(UTF8ToString(q, m)); } catch (e) { }
  const b = new Uint32Array(n + 1 + ((f.length + 3) >> 2)); b.set(HEAPU32.subarray(p >> 2, (p >> 2) + n)); b[n] = f.length; new Uint8Array(b.buffer).set(f, 4 * n + 4);
  Module.reader.postMessage(b.buffer, [b.buffer]);
});
void hs_tell(const uint32_t *p, size_t n, const uint8_t *q, size_t m) { tell_js(p, n, q, m); }
EM_JS(int32_t, hs_heard_size, (void), { return Module.heard.length ? Module.heard[0].byteLength >> 2 : 0; });
EM_JS(void, heard_js, (uint32_t *o), { HEAPU32.set(new Uint32Array(Module.heard.shift()), o >> 2); });
void hs_heard(uint32_t *o, size_t n) { if ((size_t)hs_heard_size() <= n) heard_js(o); }
void hs_letter(int32_t to, const uint32_t *p, size_t n) { letter_js(to, p, n); }
int32_t hs_answer(uint32_t *o, size_t n) { return (size_t)hs_answer_size() <= n ? answer_js(o) : -1; }
#else
void hs_visit(const uint8_t *p, size_t n) { (void)p; (void)n; }
int32_t hs_bring(const uint8_t *p, size_t n) { (void)p; (void)n; return 1; }
void hs_hand_out(const uint8_t *p, size_t n, const uint8_t *q, size_t m) { (void)p; (void)n; (void)q; (void)m; }
void hs_ask_file(void) { }
int32_t hs_brought(void) { return 0; }
int32_t hs_hands(void) { return 0; }
void hs_letter(int32_t to, const uint32_t *p, size_t n) { (void)to; (void)p; (void)n; }
int32_t hs_answer_size(void) { return 0; }
int32_t hs_reader(void) { return 0; }
void hs_tell(const uint32_t *p, size_t n, const uint8_t *q, size_t m) { (void)p; (void)n; (void)q; (void)m; }
int32_t hs_heard_size(void) { return 0; }
void hs_heard(uint32_t *o, size_t n) { (void)o; (void)n; }
int32_t hs_answer(uint32_t *o, size_t n) { (void)o; (void)n; return -1; }
#endif
