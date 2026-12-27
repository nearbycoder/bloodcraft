// What Linux has and the others spell otherwise, so the files beside this one read the same on all. On Linux this is
// nearly empty. Windows has a file of its own. It comes after the C library's headers and brings the system's.
#pragma once
#ifdef _WIN32
#include "port_win.h"
#else
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <poll.h>
#include <pthread.h>
#include <stdlib.h>
#include <netinet/in.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <sys/types.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

#ifdef __EMSCRIPTEN__
// A browser: one thread, no other programs and no sockets. What would need them is not built there (docs/WEB.md).
static inline int port_peer(int f, pid_t *pid, uid_t *uid) { (void)f; (void)pid; (void)uid; return -1; }
static inline void port_quiet(int f) { (void)f; }
static inline ssize_t port_self(char *b, size_t n) { (void)b; (void)n; return -1; }
static inline void port_tie(pid_t us) { (void)us; }
static inline uint32_t port_rtt(int f) { (void)f; return 0; }
static inline void port_close_from(int a) { (void)a; }
#elif !defined(__APPLE__)
#include <sys/prctl.h>
#include <netinet/tcp.h>
// Who is at the other end of a local socket. 0 when that is known.
static inline int port_peer(int f, pid_t *pid, uid_t *uid) { struct ucred u; socklen_t l = sizeof u; if (getsockopt(f, SOL_SOCKET, SO_PEERCRED, &u, &l)) return -1; *pid = u.pid; *uid = u.uid; return 0; }
// The program's own file. Like readlink, it does not end the text.
static inline void port_quiet(int f) { (void)f; } // MSG_NOSIGNAL does it
static inline ssize_t port_self(char *b, size_t n) { return readlink("/proc/self/exe", b, n); }
// Called in a child just started by `us`: end with that program, and gain no rights.
static inline void port_tie(pid_t us) { prctl(PR_SET_PDEATHSIG, SIGKILL); if (getppid() != us) _exit(125); prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0); }
// There and back on a TCP connection, in microseconds. 0 when unknown.
static inline uint32_t port_rtt(int f) { struct tcp_info i; socklen_t n = sizeof i; return getsockopt(f, IPPROTO_TCP, TCP_INFO, &i, &n) ? 0 : i.tcpi_rtt; }
// Closes everything from `a` up. By number, since the C library learned the call later than Linux did.
static inline void port_close_from(int a) {
#ifndef SYS_close_range
#define SYS_close_range 436
#endif
  if (syscall(SYS_close_range, a, ~0u, 0)) for (int i = a; i < 1024; i++) close(i);
}
#else
#include <mach/mach.h>
#include <mach-o/dyld.h>
#include <stdlib.h>
#include <sys/event.h>
#include <sys/un.h>
#include <netinet/tcp.h>
#ifndef SOCK_CLOEXEC
#define SOCK_CLOEXEC 0x1000000
#define SOCK_NONBLOCK 0x2000000
#endif
#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0 // port_socket sees to it
#endif
#ifndef MAP_STACK
#define MAP_STACK 0
#endif
#ifndef F_SETPIPE_SZ
#define F_SETPIPE_SZ 1031 // refused there, and nothing depends on it
#endif
// Writing to a socket whose other end is gone is an error and not a signal.
static inline void port_quiet(int f) { int y = 1; setsockopt(f, SOL_SOCKET, SO_NOSIGPIPE, &y, sizeof y); }
static inline int port_flags(int f, int how) {
  if (f < 0) return f;
  port_quiet(f);
  if (how & SOCK_CLOEXEC) fcntl(f, F_SETFD, FD_CLOEXEC);
  int now = fcntl(f, F_GETFL); fcntl(f, F_SETFL, how & SOCK_NONBLOCK ? now | O_NONBLOCK : now & ~O_NONBLOCK); return f;
}
static inline int port_socket(int d, int t, int p) { return port_flags(socket(d, t & ~(SOCK_CLOEXEC | SOCK_NONBLOCK), p), t); }
static inline int port_accept4(int l, struct sockaddr *a, socklen_t *n, int how) { return port_flags(accept(l, a, n), how); }
static inline int port_pipe2(int io[2], int how) { if (pipe(io)) return -1; if (how & O_CLOEXEC) for (int i = 0; i < 2; i++) fcntl(io[i], F_SETFD, FD_CLOEXEC); return 0; }
static inline char *port_strchrnul(const char *s, int c) { while (*s && *s != (char)c) s++; return (char *)s; }
#define socket port_socket
#define accept4 port_accept4
#define pipe2 port_pipe2
#define strchrnul port_strchrnul
static inline uint32_t port_rtt(int f) { struct tcp_connection_info i; socklen_t n = sizeof i; return getsockopt(f, IPPROTO_TCP, TCP_CONNECTION_INFO, &i, &n) ? 0 : i.tcpi_srtt * 1000; }
static inline int port_peer(int f, pid_t *pid, uid_t *uid) { gid_t g; socklen_t l = sizeof *pid; return getpeereid(f, uid, &g) || getsockopt(f, SOL_LOCAL, LOCAL_PEERPID, pid, &l) ? -1 : 0; }
static inline ssize_t port_self(char *b, size_t n) { char p[4096], r[4096]; uint32_t l = sizeof p; if (_NSGetExecutablePath(p, &l) || !realpath(p, r)) return -1; size_t k = strlen(r); if (k > n) k = n; memcpy(b, r, k); return (ssize_t)k; }
// macOS has nothing that ends a child with its parent, so a second small process waits for the game's end and then ends
// the helper, which runs in a group of its own.
static inline void port_tie(pid_t us) {
  pid_t me = getpid(), w = fork(); if (w) return;
  for (int i = 0; i < 1024; i++) close(i);
  setpgid(0, 0); int q = kqueue(); struct kevent e[2]; EV_SET(&e[0], us, EVFILT_PROC, EV_ADD, NOTE_EXIT, 0, NULL); EV_SET(&e[1], me, EVFILT_PROC, EV_ADD, NOTE_EXIT, 0, NULL);
  int gone = kevent(q, e, 1, NULL, 0, NULL) && errno == ESRCH; if (kevent(q, e + 1, 1, NULL, 0, NULL)) _exit(0);
  struct kevent k = {0}; if (!gone) while (kevent(q, NULL, 0, &k, 1, NULL) < 0 && errno == EINTR) {}
  if (gone || k.ident == (uintptr_t)us) kill(me, SIGKILL);
  _exit(0);
}
static inline void port_close_from(int a) { for (int i = a; i < 4096; i++) close(i); }
#endif
// How much memory the program holds, in megabytes, asked often and from another thread. 0 when unknown.
static inline long port_resident_mb(void) {
#ifdef __APPLE__
  // Not what is resident: a Mac short of memory squeezes pages together, and then that hardly grows.
  task_vm_info_data_t i; mach_msg_type_number_t n = TASK_VM_INFO_COUNT;
  return task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&i, &n) ? 0 : (long)(i.phys_footprint >> 20);
#else
  char b[128]; int f = open("/proc/self/statm", O_RDONLY | O_CLOEXEC); if (f < 0) return 0;
  ssize_t n = read(f, b, sizeof b - 1); close(f); if (n <= 0) return 0;
  b[n] = 0; char *p = strchr(b, ' '); return p ? strtol(p, NULL, 10) * (sysconf(_SC_PAGESIZE) / 1024) / 1024 : 0;
#endif
}
// How long a thread has worked, in nanoseconds, not how long it has waited for its turn: on a crowded machine
// those differ. 0 when unknown.
static inline int64_t port_worked_ns(pthread_t t) {
#ifdef __APPLE__
  struct thread_basic_info i; mach_msg_type_number_t n = THREAD_BASIC_INFO_COUNT;
  if (thread_info(pthread_mach_thread_np(t), THREAD_BASIC_INFO, (thread_info_t)&i, &n)) return 0;
  return ((int64_t)i.user_time.seconds + i.system_time.seconds) * 1000000000ll + ((int64_t)i.user_time.microseconds + i.system_time.microseconds) * 1000ll;
#else
  clockid_t c; struct timespec s; return pthread_getcpuclockid(t, &c) || clock_gettime(c, &s) ? 0 : s.tv_sec * 1000000000ll + s.tv_nsec;
#endif
}
#endif
