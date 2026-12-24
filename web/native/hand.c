// A worker's letters: see web/hand.blood and site/play/hand.js.
#include <emscripten.h>
#include <stdint.h>
EM_ASYNC_JS(int32_t, hw_letter_wait, (void), { return await Module.letter(); });
EM_JS(void, letter_read, (uint32_t *o), { HEAPU32.set(new Uint32Array(Module.now), o >> 2); Module.now = null; });
EM_JS(void, letter_answer, (const uint32_t *p, size_t n), { const b = HEAPU32.slice(p >> 2, (p >> 2) + n).buffer; postMessage(b, [b]); });
void hw_letter_read(uint32_t *o, size_t n) { (void)n; letter_read(o); }
void hw_letter_answer(const uint32_t *p, size_t n) { letter_answer(p, n); }
