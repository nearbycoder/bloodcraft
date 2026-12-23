// Two small threads that wait so the main loop doesn't have to. One writes what must last to a disk that may be busy for
// seconds. The other keeps a line alive while the main loop is held up all the same. Neither touches the game.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "port.h"

typedef const uint8_t *B;
static int64_t now_ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000ll + t.tv_nsec / 1000000; }
static int thread(void *(*f)(void *)) {
  pthread_t t; sigset_t all, old; sigfillset(&all); pthread_sigmask(SIG_BLOCK, &all, &old);
  int bad = pthread_create(&t, NULL, f, NULL); pthread_sigmask(SIG_SETMASK, &old, NULL); if (!bad) pthread_detach(t); return !bad;
}

// ---- lines ----
// Two bytes of 255 mean "still here" (core/veil.blood). They may only go between two whole sealed records, so a line takes
// part once the main loop says that everything it had was sent (hn_rest), and stops as soon as it sends again. Nobody is
// vouched for longer than PATIENCE: a program that hangs for good should be missed.
enum { LINES = 1024, HUSHED = 1000, PATIENCE = 30000 };
static struct { int on, owe; int64_t at; } line[LINES];
static pthread_mutex_t gate = PTHREAD_MUTEX_INITIALIZER; static int keeper; static int64_t seen;
static const uint8_t beat[2] = {255, 255};
static void *keep_lines(void *x) {
  (void)x;
  for (;;) {
    struct timespec t = {0, 250000000}; nanosleep(&t, NULL); int64_t n = now_ms(); pthread_mutex_lock(&gate);
    if (n - seen < PATIENCE) for (int f = 0; f < LINES; f++) {
      if (!line[f].on || n - line[f].at < HUSHED) continue;
      ssize_t r = send(f, beat, 2, MSG_NOSIGNAL | MSG_DONTWAIT); line[f].at = n;
      if (r > 0) line[f].owe = 2 - (int)r; else if (r < 0 && errno != EAGAIN && errno != EINTR) line[f].on = 0;
      if (line[f].owe) line[f].on = 0;
    }
    pthread_mutex_unlock(&gate);
  }
  return NULL;
}
// Around every write of the main loop. False while the end of a beat still has to go first.
int line_take(int f) {
  if (f < 0 || f >= LINES) return 1;
  pthread_mutex_lock(&gate); line[f].on = 0; line[f].at = now_ms();
  if (line[f].owe) { ssize_t r = send(f, beat + 2 - line[f].owe, line[f].owe, MSG_NOSIGNAL | MSG_DONTWAIT); if (r > 0) line[f].owe -= (int)r; }
  int ok = !line[f].owe; pthread_mutex_unlock(&gate); return ok;
}
void line_gone(int f) { if (f < 0 || f >= LINES) return; pthread_mutex_lock(&gate); line[f].on = line[f].owe = 0; line[f].at = 0; pthread_mutex_unlock(&gate); }
void hn_rest(int32_t f) {
  if (f < 0 || f >= LINES) return;
  pthread_mutex_lock(&gate); seen = now_ms(); if (!line[f].at) line[f].at = seen; if (!line[f].owe) line[f].on = 1;
  if (!keeper) keeper = thread(keep_lines);
  pthread_mutex_unlock(&gate);
}

// ---- the disk ----
// In order, one after another. `data` NULL means the file is written already and only has to be made to last.
struct job { struct job *next; char *path; uint8_t *data; size_t n; int64_t id; };
static struct job *head, **tail = &head; static pthread_mutex_t desk = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t more = PTHREAD_COND_INITIALIZER, less = PTHREAD_COND_INITIALIZER;
static int clerk; static int64_t given, done; static int64_t failed[16]; static unsigned nfailed;
#ifdef _WIN32
// A folder can't be flushed there; port_rename waits until its change is on the disk instead.
static int flush_dir(const char *p) { (void)p; return 1; }
// Only a file open for writing can be.
enum { TO_FLUSH = O_RDWR };
#else
enum { TO_FLUSH = O_RDONLY };
static int flush_dir(const char *p) { char d[4096]; snprintf(d, sizeof d, "%s", p); char *s = strrchr(d, '/'); if (s == d) s++; if (s) *s = 0; int f = open(s ? d : ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC); if (f < 0) return 0; int r = fsync(f); close(f); return !r; }
#endif
static int put(struct job *j) {
  if (!j->data) { int f = open(j->path, TO_FLUSH | O_CLOEXEC); if (f < 0) return errno == ENOENT; fsync(f); close(f); return flush_dir(j->path); }
  // Written beside the old one and then swapped in, so a crash can't leave half a file.
  char t[4096]; if (snprintf(t, sizeof t, "%s.new", j->path) >= (int)sizeof t) return 0;
  int f = open(t, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644); if (f < 0) return 0;
  size_t g = 0; while (g < j->n) { ssize_t r = write(f, j->data + g, j->n - g); if (r < 0 && errno == EINTR) continue; if (r <= 0) break; g += (size_t)r; }
  int ok = g == j->n && !fsync(f); ok = !close(f) && ok; ok = ok && !rename(t, j->path); if (!ok) unlink(t); else flush_dir(j->path); return ok;
}
static void *work(void *x) {
  (void)x;
  for (;;) {
    pthread_mutex_lock(&desk); while (!head) pthread_cond_wait(&more, &desk);
    struct job *j = head; pthread_mutex_unlock(&desk); int ok = put(j);
    pthread_mutex_lock(&desk); head = j->next; if (!head) tail = &head; done = j->id; if (!ok) failed[nfailed++ % 16] = j->id; pthread_cond_broadcast(&less); pthread_mutex_unlock(&desk);
    free(j->path); free(j->data); free(j);
  }
  return NULL;
}
static int64_t ask(B p, size_t pn, uint8_t *data, size_t n) {
  struct job *j = calloc(1, sizeof *j); j->path = malloc(pn + 1); memcpy(j->path, p, pn); j->path[pn] = 0; j->data = data; j->n = n;
  pthread_mutex_lock(&desk); if (!clerk) clerk = thread(work);
  int64_t id = j->id = ++given; if (clerk) { *tail = j; tail = &j->next; pthread_cond_signal(&more); } pthread_mutex_unlock(&desk);
  // No thread to be had: then it is done here after all.
  if (!clerk) { int ok = put(j); pthread_mutex_lock(&desk); done = id; if (!ok) failed[nfailed++ % 16] = id; pthread_mutex_unlock(&desk); free(j->path); free(j->data); free(j); }
  return id;
}
// Writes a whole file, some time soon. Returns a number to ask after it with.
int64_t hs_disk_keep(B p, size_t pn, B d, size_t n) { uint8_t *b = malloc(n + 1); memcpy(b, d, n); return ask(p, pn, b, n); }
// Makes sure that a file which is there already will still be after a power cut.
void hs_disk_flush(B p, size_t pn) { ask(p, pn, NULL, 0); }
// 1 it is safe, 0 it could not be written, -1 not yet. With `wait`, not before it is one or the other. 0 asks after all.
int32_t hs_disk_kept(int64_t id, int32_t wait) {
  pthread_mutex_lock(&desk); if (!id) id = given; while (wait && done < id) pthread_cond_wait(&less, &desk);
  int r = done < id ? -1 : 1; for (int i = 0; i < 16; i++) if (failed[i] == id) r = 0; pthread_mutex_unlock(&desk); return r;
}
