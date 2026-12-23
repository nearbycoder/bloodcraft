#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef const uint8_t *B;
static struct T { void (*send)(B, size_t); int32_t (*block)(int32_t, int32_t, int32_t); int32_t (*id)(B, size_t); float (*stat)(uint32_t); double (*load)(uint32_t); void (*store)(uint32_t, double); B (*ask)(B, size_t, size_t *); int32_t (*trait)(int32_t); } *t;
static B got; static size_t got_n;
// Once, by the game, before any plugin code runs. A plugin that calls it changes nothing.
void bcs_bind(uint64_t p) { if (!t) t = (struct T *)p; }
void bcs_send(B p, size_t n) { if (t) t->send(p, n); }
int32_t bcs_block(int32_t x, int32_t y, int32_t z) { return t ? t->block(x, y, z) : 0; }
int32_t bcs_id(B p, size_t n) { return t ? t->id(p, n) : -1; }
float bcs_stat(uint32_t i) { return t ? t->stat(i) : 0; }
double bcs_load(uint32_t i) { return t ? t->load(i) : 0; }
void bcs_store(uint32_t i, double v) { if (t) t->store(i, v); }
uint32_t bcs_ask(B p, size_t n) { got_n = 0; if (t) got = t->ask(p, n, &got_n); return (uint32_t)got_n; }
void bcs_take(uint8_t *o, size_t n) { if (n > got_n) n = got_n; if (n) memcpy(o, got, n); }
int32_t bcs_trait(int32_t id) { return t ? t->trait(id) : 0; }
