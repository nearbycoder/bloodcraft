// Sockets: the door others join through, dialling out, and calls on the local network.
// Nothing here blocks the game. Everything crosses as numbers or (pointer, length) pairs.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef _WIN32
#include <arpa/inet.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netdb.h>
#include <netinet/tcp.h>
#endif
#include "port.h"

typedef const uint8_t *B;
static char *cstr(char *o, size_t cap, B p, size_t n) { if (n >= cap) n = cap - 1; memcpy(o, p, n); o[n] = 0; return o; }

// Little waits unsent in the kernel, so what the server decides to send now is what goes next.
static int tune(int f) {
  int y = 1, low = 32768; port_quiet(f); setsockopt(f, IPPROTO_TCP, TCP_NODELAY, &y, sizeof y); setsockopt(f, IPPROTO_TCP, TCP_NOTSENT_LOWAT, &low, sizeof low);
  fcntl(f, F_SETFL, fcntl(f, F_GETFL) | O_NONBLOCK); fcntl(f, F_SETFD, FD_CLOEXEC); return f;
}
// `at` is the address to listen on, or empty for every one this machine has.
int32_t hn_listen(B at, size_t an, uint32_t port) {
  char h[64]; cstr(h, sizeof h, at, an); int y = 1, n = 0, f; struct sockaddr_in6 six = {.sin6_family = AF_INET6, .sin6_port = htons((uint16_t)port), .sin6_addr = in6addr_any};
  struct sockaddr_in four = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port)}; int is4 = h[0] && inet_pton(AF_INET, h, &four.sin_addr) == 1;
  if (h[0] && !is4 && inet_pton(AF_INET6, h, &six.sin6_addr) != 1) return -1;
  f = socket(is4 ? AF_INET : AF_INET6, SOCK_STREAM | SOCK_CLOEXEC, 0); if (f < 0) return -1;
  setsockopt(f, SOL_SOCKET, SO_REUSEADDR, &y, sizeof y); if (!is4) setsockopt(f, IPPROTO_IPV6, IPV6_V6ONLY, &n, sizeof n);
  if (bind(f, is4 ? (void *)&four : (void *)&six, is4 ? sizeof four : sizeof six) || listen(f, 16)) { close(f); return -1; } return tune(f);
}
int32_t hn_accept(int32_t l) { int f = l < 0 ? -1 : accept4(l, NULL, NULL, SOCK_CLOEXEC); return f < 0 ? -1 : tune(f); }
// The port a listening socket got, for a listen on port 0.
uint32_t hn_port(int32_t f) { struct sockaddr_storage a; socklen_t n = sizeof a; if (f < 0 || getsockname(f, (void *)&a, &n)) return 0; return ntohs(a.ss_family == AF_INET ? ((struct sockaddr_in *)&a)->sin_port : ((struct sockaddr_in6 *)&a)->sin6_port); }

static int32_t name_of(const struct sockaddr_storage *a, uint8_t *b, size_t n) {
  char t[64] = ""; const struct in6_addr *s = &((const struct sockaddr_in6 *)a)->sin6_addr;
  if (a->ss_family == AF_INET) inet_ntop(AF_INET, &((const struct sockaddr_in *)a)->sin_addr, t, sizeof t);
  else if (a->ss_family == AF_INET6 && IN6_IS_ADDR_V4MAPPED(s)) inet_ntop(AF_INET, s->s6_addr + 12, t, sizeof t);
  else if (a->ss_family == AF_INET6) inet_ntop(AF_INET6, s, t, sizeof t);
  size_t k = strlen(t); if (k > n) k = 0; memcpy(b, t, k); return (int32_t)k;
}
// The address at the other end, as text.
int32_t hn_from(int32_t f, uint8_t *b, size_t n) { struct sockaddr_storage a; socklen_t l = sizeof a; return getpeername(f, (void *)&a, &l) ? 0 : name_of(&a, b, n); }

// ---- dialling: a thread each, so a slow name lookup never holds up a frame ----
struct call { char host[256]; uint32_t port; int fd; atomic_int state; }; // 0 working, 1 done, 2 abandoned
static atomic_int busy;
static int reach(const char *h, uint32_t port) {
  char p[8]; snprintf(p, sizeof p, "%u", port & 65535); struct addrinfo q = {.ai_socktype = SOCK_STREAM}, *r, *i; int f = -1; if (getaddrinfo(h, p, &q, &r)) return -1;
  for (i = r; i; i = i->ai_next) {
    f = socket(i->ai_family, SOCK_STREAM | SOCK_CLOEXEC, 0); if (f < 0) continue; struct timeval t = {5, 0}; setsockopt(f, SOL_SOCKET, SO_SNDTIMEO, &t, sizeof t);
    if (!connect(f, i->ai_addr, i->ai_addrlen)) break; close(f); f = -1;
  }
  freeaddrinfo(r); return f < 0 ? -1 : tune(f);
}
static void *dialler(void *v) {
  struct call *c = v; c->fd = reach(c->host, c->port); int was = 0;
  if (!atomic_compare_exchange_strong(&c->state, &was, 1)) { if (c->fd >= 0) close(c->fd); free(c); }
  atomic_fetch_sub(&busy, 1); return NULL;
}
uint64_t hn_dial(B h, size_t n, uint32_t port) {
  struct call *c = calloc(1, sizeof *c); pthread_t t; if (!c) return 0; cstr(c->host, sizeof c->host, h, n); c->port = port; c->fd = -1;
  sigset_t all, old; sigfillset(&all); pthread_sigmask(SIG_BLOCK, &all, &old); atomic_fetch_add(&busy, 1);
  int bad = pthread_create(&t, NULL, dialler, c); pthread_sigmask(SIG_SETMASK, &old, NULL);
  if (bad) { atomic_fetch_sub(&busy, 1); free(c); return 0; } pthread_detach(t); return (uint64_t)c;
}
// -2 still trying, -1 nobody there, else the connection. Anything but -2 ends the call.
int32_t hn_dialled(uint64_t h) { struct call *c = (void *)h; if (!c) return -1; if (atomic_load(&c->state) != 1) return -2; int f = c->fd; free(c); return f; }
void hn_hang(uint64_t h) { struct call *c = (void *)h; int was = 0; if (!c) return; if (!atomic_compare_exchange_strong(&c->state, &was, 2)) { if (c->fd >= 0) close(c->fd); free(c); } }
int32_t hn_busy(void) { return atomic_load(&busy); }
// How many sockets this program has open. Files don't count: worlds are written by a thread of their own, whenever it gets to it.
#ifdef _WIN32
int32_t hn_sockets(void) { return port_sockets(); }
#else
int32_t hn_sockets(void) {
  int n = 0, kind; long most = sysconf(_SC_OPEN_MAX); if (most < 0 || most > 65536) most = 65536;
  for (int f = 0; f < most; f++) { socklen_t l = sizeof kind; n += !getsockopt(f, SOL_SOCKET, SO_TYPE, &kind, &l); }
  return n;
}
#endif

// Bytes read, 0 for nothing yet, -1 once closed.
// There and back in microseconds, as the system measured it while connecting. 0 if it can't say.
uint32_t hn_delay(int32_t f) { return f < 0 ? 0 : port_rtt(f); }
int32_t hn_read(int32_t f, uint8_t *b, size_t n) { ssize_t r = recv(f, b, n, 0); return r > 0 ? (int32_t)r : r < 0 && (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) ? 0 : -1; }
// In steady.c, which speaks when we can't.
int line_take(int f); void line_gone(int f);
int32_t hn_write(int32_t f, B b, size_t n) { if (!n || !line_take(f)) return 0; if (n > 1 << 30) n = 1 << 30; ssize_t r = send(f, b, n, MSG_NOSIGNAL); return r >= 0 ? (int32_t)r : errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR ? 0 : -1; }
// Lets what was written arrive before the end does.
void hn_close(int32_t f) { if (f >= 0) { line_gone(f); shutdown(f, SHUT_WR); close(f); } }

// ---- this machine ----
static int skip(const struct ifaddrs *i) { return !i->ifa_addr || i->ifa_flags & IFF_LOOPBACK || !(i->ifa_flags & IFF_RUNNING) || !strncmp(i->ifa_name, "docker", 6) || !strncmp(i->ifa_name, "br-", 3) || !strncmp(i->ifa_name, "veth", 4) || !strncmp(i->ifa_name, "virbr", 5); }
// Every address a friend could try, one a line: the local network's first, then tunnels, then IPv6.
int32_t hn_addresses(uint8_t *b, size_t n) {
  struct ifaddrs *l, *i; size_t g = 0; if (getifaddrs(&l)) return 0;
  for (int pass = 0; pass < 3; pass++) for (i = l; i; i = i->ifa_next) {
    if (skip(i) || i->ifa_addr->sa_family != (pass < 2 ? AF_INET : AF_INET6) || (pass < 2 && !!(i->ifa_flags & IFF_POINTOPOINT) != pass)) continue;
    if (pass == 2 && IN6_IS_ADDR_LINKLOCAL(&((struct sockaddr_in6 *)i->ifa_addr)->sin6_addr)) continue;
    char t[64]; int32_t k = name_of((void *)i->ifa_addr, (uint8_t *)t, sizeof t); if (!k || g + k + 1 > n) continue;
    memcpy(b + g, t, k); g += k; b[g++] = '\n';
  }
  freeifaddrs(l); return (int32_t)g;
}

// ---- calls on the local network ----
int32_t hn_ear(B at, size_t an, uint32_t port) {
  char h[64]; cstr(h, sizeof h, at, an); struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port)}; int y = 1; if (h[0] && inet_pton(AF_INET, h, &a.sin_addr) != 1) return -1;
  int f = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0); if (f < 0) return -1;
  setsockopt(f, SOL_SOCKET, SO_REUSEADDR, &y, sizeof y); setsockopt(f, SOL_SOCKET, SO_REUSEPORT, &y, sizeof y); setsockopt(f, SOL_SOCKET, SO_BROADCAST, &y, sizeof y);
  if (bind(f, (void *)&a, sizeof a)) { close(f); return -1; } return f;
}
// Calls out to `to`, or to everyone on each local network when it is empty. A world open on one address
// only, `at`, calls from there, since listeners join whoever they heard.
void hn_call(B at, size_t an, B to, size_t tn, uint32_t port, B b, size_t n) {
  char h[64]; cstr(h, sizeof h, to, tn); struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port)}; int y = 1, f = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0); if (f < 0) return;
  char s[64]; cstr(s, sizeof s, at, an); struct sockaddr_in o = {.sin_family = AF_INET}; if (s[0] && inet_pton(AF_INET, s, &o.sin_addr) == 1) (void)!bind(f, (void *)&o, sizeof o);
  setsockopt(f, SOL_SOCKET, SO_BROADCAST, &y, sizeof y); struct ifaddrs *l, *i;
  if (h[0]) { if (inet_pton(AF_INET, h, &a.sin_addr) == 1) sendto(f, b, n, 0, (void *)&a, sizeof a); }
  else if (!getifaddrs(&l)) {
    for (i = l; i; i = i->ifa_next) if (!skip(i) && i->ifa_addr->sa_family == AF_INET && i->ifa_flags & IFF_BROADCAST && i->ifa_broadaddr) { a.sin_addr = ((struct sockaddr_in *)i->ifa_broadaddr)->sin_addr; sendto(f, b, n, 0, (void *)&a, sizeof a); }
    freeifaddrs(l);
  }
  close(f);
}
// One call heard: its bytes in `b`, who sent it in `who`. 0 when there is none.
int32_t hn_heard(int32_t f, uint8_t *b, size_t n, uint8_t *who, size_t wn, uint32_t *wl) {
  struct sockaddr_storage a; socklen_t l = sizeof a; *wl = 0; if (f < 0) return 0; ssize_t r = recvfrom(f, b, n, 0, (void *)&a, &l); if (r <= 0) return 0; *wl = (uint32_t)name_of(&a, who, wn); return (int32_t)r;
}

// ---- a server's console ----
// What was typed since last time. 0 for nothing, -1 when nobody can type any more.
int32_t hn_typed(uint8_t *b, size_t n) { struct pollfd p = {.fd = 0, .events = POLLIN}; if (poll(&p, 1, 0) <= 0) return 0; if (!(p.revents & (POLLIN | POLLHUP))) return p.revents ? -1 : 0; ssize_t r = read(0, b, n); return r > 0 ? (int32_t)r : r < 0 && errno == EAGAIN ? 0 : -1; }

static volatile sig_atomic_t halt; static void on_quit(int s) { (void)s; halt = 1; }
#ifdef _WIN32
void hn_catch(void) { port_on_end(on_quit); }
#else
void hn_catch(void) { signal(SIGINT, on_quit); signal(SIGTERM, on_quit); }
#endif
int32_t hn_quit(void) { return halt; }
