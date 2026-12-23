// tunnel.c on Windows. Hosting by invite code isn't there yet: no helper is found, so the game says that friends can join
// on the same network, and nothing below that is ever asked for. Keeping secrets to this user works as elsewhere.
#pragma once
typedef const uint8_t *B;
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }
int32_t hs_tube_find(uint8_t *b, size_t n) { (void)b; (void)n; return 0; }
int32_t hs_tube_fetcher(uint8_t *b, size_t n) { (void)b; (void)n; return 0; }
int32_t hs_tube_room(uint8_t *b, size_t n) { (void)b; (void)n; return 0; }
void hs_tube_unroom(B d, size_t dn) { (void)d; (void)dn; }
int32_t hs_tube_hide(B at, size_t an, B b, size_t n) { char p[4096]; return port_hide(cstr(p, sizeof p, at, an), b, n); }
int32_t hs_tube_vault(B at, size_t an) { char p[4096]; return port_vault(cstr(p, sizeof p, at, an)); }
int32_t hs_tube_hidden(B at, size_t an) { char p[4096]; return port_hidden(cstr(p, sizeof p, at, an)); }
int32_t hs_tube_start(B prog, size_t pn, B room, size_t rn, B args, size_t an) { (void)prog; (void)pn; (void)room; (void)rn; (void)args; (void)an; return 0; }
int32_t hs_tube_read(int32_t h, uint8_t *b, size_t n) { (void)h; (void)b; (void)n; return -1; }
int32_t hs_tube_over(int32_t h) { (void)h; return 254; }
int32_t hs_tube_pid(int32_t h) { (void)h; return 0; }
void hs_tube_stop(int32_t h, uint32_t wait) { (void)h; (void)wait; }
void hs_tube_tend(void) {}
void hs_tube_end(void) {}
int32_t hs_tube_door(B room, size_t n) { (void)room; (void)n; return -1; }
int32_t hs_tube_visitor(int32_t door, int32_t h) { (void)door; (void)h; return -1; }
int32_t hs_tube_trial(void) { return 0; }
int32_t hs_tube_tty(void) { return _isatty(2); }
