// Windows, spelled the way Linux spells it, for the files beside this one. Only what they use, and only as they use it.
//
// A "file descriptor" here is a place in a table of our own (port_win.c) that holds a file, a pipe or a socket, so small
// numbers mean what they mean elsewhere. Paths are UTF-8 with either slash, and may be long.
#pragma once
#ifndef _CRT_SECURE_NO_WARNINGS
#define _CRT_SECURE_NO_WARNINGS
#endif
#ifndef _CRT_NONSTDC_NO_WARNINGS
#define _CRT_NONSTDC_NO_WARNINGS
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <errno.h>
#include <fcntl.h>
#include <io.h>
#include <process.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#undef near
#undef far
#undef NEAR
#undef FAR
#define NEAR // what Windows' own headers still say, and meant as nothing
#define FAR
#undef CLOCK_MONOTONIC
#undef CLOCK_THREAD_CPUTIME_ID
#undef pthread_sigmask

typedef intptr_t port_ssize; typedef int port_pid; typedef unsigned port_uid;
#define ssize_t port_ssize
#define pid_t port_pid
#define uid_t port_uid
#define mode_t int
#define off_t int64_t
#define umask(m) ((void)(m), 0)

// ---- time ----
enum { PORT_MONOTONIC = 1, PORT_THREAD_CPU = 3 };
#define CLOCK_MONOTONIC PORT_MONOTONIC
#define CLOCK_THREAD_CPUTIME_ID PORT_THREAD_CPU
#define clockid_t int
int port_clock(int which, struct timespec *t);
int port_sleep(const struct timespec *t);
#define clock_gettime port_clock
#define nanosleep(t, left) port_sleep(t)
#define gmtime_r(at, o) (gmtime_s(o, at) ? NULL : (o))
#define localtime_r(at, o) (localtime_s(o, at) ? NULL : (o))
#define usleep(us) port_sleep(&(struct timespec){(us) / 1000000, (long)((us) % 1000000) * 1000})

// ---- files ----
#ifndef O_CLOEXEC
#define O_CLOEXEC 0 // nothing is ever inherited unless port_start says so
#endif
#define O_NONBLOCK 0x100000
#define O_NOFOLLOW 0x400000
#define O_DIRECTORY 0x200000
int port_open(const char *p, int how, ...);
ssize_t port_read(int f, void *b, size_t n);
ssize_t port_pread(int f, void *b, size_t n, uint64_t at); // files only
ssize_t port_write(int f, const void *b, size_t n);
int port_close(int f);
int port_fsync(int f);
int port_unlink(const char *p);
// What a file is. `lstat` says it of a link itself, `stat` of what the link leads to. The mode says 0600 when only this user, Windows and its administrators may
// open it, else 0644. It belongs to `getuid()`, also when one of those two made it for them.
struct port_stat { int st_mode; int64_t st_size, st_changed; unsigned st_uid; }; // no st_mtime: that name may be a macro
int port_fstat(int f, struct port_stat *s); int port_stat(const char *p, struct port_stat *s); int port_lstat(const char *p, struct port_stat *s);
#define stat port_stat
#define fstat port_fstat
#define lstat port_lstat
#define fchmod(f, m) ((void)(f), -1)
#undef S_ISREG
#undef S_ISDIR
#undef S_ISSOCK
#define S_ISREG(m) (((m) & 0170000) == 0100000)
#define S_ISDIR(m) (((m) & 0170000) == 0040000)
#define S_ISSOCK(m) (((m) & 0170000) == 0140000)
int port_rename(const char *a, const char *b);
int port_access(const char *p, int how); // whether there is such a file; Windows has no mark for "may run"
wchar_t *port_wide(const char *p, wchar_t *o, size_t n); // a path as Windows wants it
char *port_narrow(const wchar_t *w, char *o, size_t n);  // and as we do, with forward slashes
#define open port_open
#define read port_read
#define write port_write
#define close port_close
#define fsync port_fsync
#define unlink port_unlink
#define rename port_rename
#define access port_access
#define pread port_pread
#ifndef X_OK
#define X_OK 1
#endif
#define dprintf(f, ...) ((void)(f), fprintf(stderr, __VA_ARGS__), fflush(stderr))
#define strchrnul port_strchrnul
static inline char *port_strchrnul(const char *s, int c) { while (*s && *s != (char)c) s++; return (char *)s; }

// ---- sockets ----
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
struct sockaddr_un { unsigned short sun_family; char sun_path[108]; };
#define SOCK_CLOEXEC 0x1000000
#define SOCK_NONBLOCK 0x2000000
#define MSG_NOSIGNAL 0
#define MSG_DONTWAIT 0x4000000
#define SHUT_WR SD_SEND
#define SO_REUSEPORT 0x7001
#define TCP_NOTSENT_LOWAT 0x7002
#ifndef F_GETFD
#define F_GETFD 1
#define F_SETFD 2
#define F_GETFL 3
#define F_SETFL 4
#define FD_CLOEXEC 1
#endif
int port_socket(int d, int t, int p);
int port_accept4(int l, struct sockaddr *a, socklen_t *n, int how);
int port_bind(int f, const struct sockaddr *a, socklen_t n);
int port_listen(int f, int many);
int port_connect(int f, const struct sockaddr *a, socklen_t n);
int port_shutdown(int f, int how);
int port_getsockname(int f, struct sockaddr *a, socklen_t *n);
int port_getpeername(int f, struct sockaddr *a, socklen_t *n);
int port_setsockopt(int f, int level, int what, const void *v, socklen_t n);
ssize_t port_sendto(int f, const void *b, size_t n, int how, const struct sockaddr *a, socklen_t an);
ssize_t port_recvfrom(int f, void *b, size_t n, int how, struct sockaddr *a, socklen_t *an);
int port_fcntl(int f, int what, ...);
struct port_pollfd { int fd; short events, revents; };
int port_poll(struct port_pollfd *p, int n, int ms); // sockets, and 0 for what is typed at a console
// Looking a name up needs Windows' sockets begun, and for somebody who only joins it is the first thing asked of them.
int port_getaddrinfo(const char *host, const char *port, const struct addrinfo *want, struct addrinfo **out);
#define getaddrinfo port_getaddrinfo
#define socket port_socket
#define accept4 port_accept4
#define accept(l, a, n) port_accept4(l, a, n, 0)
#define bind port_bind
#define listen port_listen
#define connect port_connect
#define shutdown port_shutdown
#define getsockname port_getsockname
#define getpeername port_getpeername
#define setsockopt port_setsockopt
#define send(f, b, n, how) port_sendto(f, b, n, how, NULL, 0)
#define sendto port_sendto
#define recv(f, b, n, how) port_recvfrom(f, b, n, how, NULL, NULL)
#define recvfrom port_recvfrom
#define fcntl port_fcntl
#define pollfd port_pollfd
#define poll port_poll
#define port_quiet(f) ((void)(f))
// Who is at the other end of a local socket. Their number is `getuid()` if it is the user who runs this, and another if not.
int port_peer(int f, pid_t *pid, uid_t *uid);
uint32_t port_rtt(int f); // microseconds, 0 when Windows can't tell
#define getuid() 1u
#define geteuid() 1u
#define getpid() ((int)GetCurrentProcessId())

#define IFF_POINTOPOINT 0x8
#define IFF_RUNNING 0x40
struct ifaddrs { struct ifaddrs *ifa_next; char ifa_name[128]; unsigned ifa_flags; struct sockaddr *ifa_addr, *ifa_broadaddr; struct sockaddr_storage at, all; };
int getifaddrs(struct ifaddrs **o);
#define freeifaddrs free

// ---- threads ----
typedef HANDLE port_thread;
#define pthread_t port_thread
#define pthread_mutex_t SRWLOCK
#define pthread_cond_t CONDITION_VARIABLE
#define PTHREAD_MUTEX_INITIALIZER SRWLOCK_INIT
#define PTHREAD_COND_INITIALIZER CONDITION_VARIABLE_INIT
#define pthread_mutex_lock AcquireSRWLockExclusive
#define pthread_mutex_unlock ReleaseSRWLockExclusive
#define pthread_cond_wait(c, m) SleepConditionVariableSRW(c, m, INFINITE, 0)
#define pthread_cond_signal WakeConditionVariable
#define pthread_cond_broadcast WakeAllConditionVariable
int port_thread_start(pthread_t *t, void *(*f)(void *), void *x);
#define pthread_create(t, how, f, x) port_thread_start(t, f, x)
#define pthread_detach CloseHandle
typedef int sigset_t; // there are no signals to keep away from a thread
#define sigfillset(s) ((void)(*(s) = 0))
#define pthread_sigmask(how, a, b) ((void)(a), (void)(b))

// ---- this program and others ----
ssize_t port_self(char *b, size_t n);
long port_resident_mb(void);
// Calls `f` when the console asks us to stop: Ctrl+C, closing its window, logging off. Those last two end the program as
// soon as we answer, so the answer waits until the game has saved and gone, for as long as Windows allows.
void port_on_end(void (*f)(int));
int port_sockets(void); // open now
// Starts a program without a window in a job of its own, so that ending the job ends all it started, and so does our own
// end, however it comes. `v` is its arguments. `env` replaces the environment, or with `add` comes on top of ours,
// where a name without `=` is taken away. It reads the file `in`, or nothing. What it
// prints goes to the file `log`, or into a pipe that is read at `*out`. Only programs: a .cmd or .bat reads its arguments
// again as commands, and what people say in the game may be among them. Its number, 0 when it can't be started.
int port_start(const char *prog, char *const *v, char *const *env, int add, const char *dir, const char *in, const char *log, int *out, int gently);
int port_over(int child, int *code); // 1 once it has ended. The number is spent then.
int port_child_pid(int child);
void port_end(int child);
void port_hold(int child, size_t megabytes, int seconds); // it and all it starts end when they use more
ssize_t port_random(void *b, size_t n);
#define getrandom(b, n, how) port_random(b, n)
// Finds a program in our own PATH: `name` with `ending` behind it.
int port_find(const char *name, const char *ending, char *o, size_t n);
// A folder or a file only this user can open. `hidden` tells whether one is.
int port_vault(const char *p); int port_hide(const char *p, const void *b, size_t n); int port_hidden(const char *p);
