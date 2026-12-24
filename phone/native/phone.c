// Gets a phone ready for the game: a folder to keep things in, the files that come along put there, and somewhere for
// what the game says. The game itself knows nothing of this; it is told its folder as on a computer.
#include <SDL3/SDL.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
extern void (*hs_anew)(void); // in game/native/life.c, as is all of hs_
void hs_hush(int32_t on);
extern int32_t (*hs_teller)(char *o, size_t n);
extern int32_t (*hs_warmth)(void);
extern void (*hs_rater)(void *window, int32_t fps);
extern void (*hs_sharer)(const char *text);
#ifdef __ANDROID__
#include <android/log.h>
#include <dlfcn.h>
#include <jni.h>
#include <sys/syscall.h>
#include <sys/system_properties.h>
#include <sys/utsname.h>
// Blood asks this for the processor and picks the numbers of system calls by it. An emulated phone that translates this
// app for an Intel computer answers with that computer, and Android ends an app for a wrong number. It is built for one
// processor only, so that is the answer.
int uname(struct utsname *u) { int r = (int)syscall(SYS_uname, u); if (!r) strcpy(u->machine, "aarch64"); return r; }
#include <pthread.h>
// What a program writes goes nowhere on Android, so it is passed on to the system's log and kept in last-run.txt.
static int ears; static FILE *kept;
static void *listen_on(void *x) {
  char b[2048]; size_t n = 0; ssize_t r; (void)x;
  while ((r = read(ears, b + n, sizeof b - 1 - n)) > 0) {
    n += (size_t)r; b[n] = 0; char *s = b, *e;
    while ((e = strchr(s, '\n'))) { *e = 0; __android_log_write(ANDROID_LOG_INFO, "bloodcraft", s); if (kept) { fprintf(kept, "%s\n", s); fflush(kept); } s = e + 1; }
    n = strlen(s); memmove(b, s, n); if (n == sizeof b - 1) n = 0;
  }
  return NULL;
}
static void hear(void) {
  int io[2]; pthread_t t; if (pipe(io)) return;
  ears = io[0]; kept = fopen("last-run.txt", "w"); dup2(io[1], 1); dup2(io[1], 2); close(io[1]); setvbuf(stdout, NULL, _IOLBF, 0);
  if (!pthread_create(&t, NULL, listen_on, NULL)) pthread_detach(t);
}
// Blood shows only its own names to the outside, so Java is given this one by hand.
static void JNICALL hush(JNIEnv *e, jclass c, jboolean on) { (void)e; (void)c; hs_hush(on); }
static void meet_java(void) {
  JNIEnv *e = SDL_GetAndroidJNIEnv(); jobject a = SDL_GetAndroidActivity(); if (!e || !a) return;
  jclass c = (*e)->GetObjectClass(e, a); const JNINativeMethod m = {"hush", "(Z)V", (void *)hush};
  if (c && (*e)->RegisterNatives(e, c, &m, 1)) (*e)->ExceptionClear(e);
  jmethodID t = c ? (*e)->GetStaticMethodID(e, c, "trial", "()Ljava/lang/String;") : NULL; jstring o = t ? (jstring)(*e)->CallStaticObjectMethod(e, c, t) : NULL;
  if (!o) { (*e)->ExceptionClear(e); return; }
  const char *b = (*e)->GetStringUTFChars(e, o, NULL); if (!b) return;
  setenv("BLOODCRAFT_TRIAL", "1", 1); if (*b) setenv("BLOODCRAFT_OPTIONS", b, 1);
  (*e)->ReleaseStringUTFChars(e, o, b);
}
static void anew(void) {
  JNIEnv *e = SDL_GetAndroidJNIEnv(); jobject a = SDL_GetAndroidActivity(); if (!e || !a) return;
  jclass c = (*e)->GetObjectClass(e, a); jmethodID m = c ? (*e)->GetStaticMethodID(e, c, "anew", "()V") : NULL; if (m) (*e)->CallStaticVoidMethod(e, c, m);
}
static void share(const char *text) {
  JNIEnv *e = SDL_GetAndroidJNIEnv(); jobject a = SDL_GetAndroidActivity(); if (!e || !a) return;
  jclass c = (*e)->GetObjectClass(e, a); jmethodID m = c ? (*e)->GetStaticMethodID(e, c, "share", "(Ljava/lang/String;)V") : NULL; jstring t = m ? (*e)->NewStringUTF(e, text) : NULL;
  if (t) (*e)->CallStaticVoidMethod(e, c, m, t);
  if ((*e)->ExceptionCheck(e)) (*e)->ExceptionClear(e);
}
// Since Android 11.
static void rate(void *window, int32_t fps) {
  static int32_t (*set)(void *, float, int8_t); static int asked;
  if (!asked) { asked = 1; void *lib = dlopen("libandroid.so", RTLD_NOW); if (lib) set = (int32_t (*)(void *, float, int8_t))dlsym(lib, "ANativeWindow_setFrameRate"); }
  if (set) set(window, fps > 0 ? (float)fps : 120.0f, 0);
}
// How warm it is can be asked since Android 11.
static int32_t warmth(void) {
  static int (*state)(void *); static void *heat; static int asked;
  if (!asked) { asked = 1; void *lib = dlopen("libandroid.so", RTLD_NOW); void *(*get)(void) = lib ? (void *(*)(void))dlsym(lib, "AThermal_acquireManager") : NULL; state = lib ? (int (*)(void *))dlsym(lib, "AThermal_getCurrentThermalStatus") : NULL; if (get && state) heat = get(); }
  return heat ? state(heat) : -1;
}
static int32_t tell(char *o, size_t n) {
  char who[PROP_VALUE_MAX] = "", what[PROP_VALUE_MAX] = "", sys[PROP_VALUE_MAX] = "", chip[PROP_VALUE_MAX] = ""; long kb = 0; char l[160];
  __system_property_get("ro.product.manufacturer", who); __system_property_get("ro.product.model", what); __system_property_get("ro.build.version.release", sys); __system_property_get("ro.soc.model", chip);
  FILE *f = fopen("/proc/self/status", "r"); while (f && fgets(l, sizeof l, f)) if (sscanf(l, "VmRSS: %ld", &kb) == 1) break;
  if (f) fclose(f);
  return SDL_snprintf(o, n, "phone %s %s, Android %s, %s, pages of %d KB\nmemory %ld\nheat %d\n", who, what, sys, chip, getpagesize() / 1024, kb / 1024, warmth());
}
#else
#include <mach/mach.h>
#include <sys/sysctl.h>
int32_t (*hy_heat)(void); // in ios/main.m
static int32_t warmth(void) { return hy_heat ? hy_heat() : -1; }
static int32_t tell(char *o, size_t n) {
  char what[64] = "", sys[64] = ""; size_t a = sizeof what, b = sizeof sys; sysctlbyname("hw.machine", what, &a, NULL, 0); sysctlbyname("kern.osproductversion", sys, &b, NULL, 0);
  task_vm_info_data_t v; mach_msg_type_number_t c = TASK_VM_INFO_COUNT; long mb = task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&v, &c) ? 0 : (long)(v.phys_footprint >> 20);
  return SDL_snprintf(o, n, "phone %s, iOS %s\nmemory %ld\nheat %d\n", what, sys, mb, warmth());
}
static void meet_java(void) {}
static void anew(void) {} // iOS keeps what an app draws with
static void rate(void *window, int32_t fps) { (void)window; (void)fps; }
static void hear(void) { freopen("last-run.txt", "w", stderr); setvbuf(stderr, NULL, _IONBF, 0); } // or it keeps the last lines to itself
#endif

static void folders(char *p) { for (char *s = p + 1; *s; s++) if (*s == '/') { *s = 0; mkdir(p, 0700); *s = '/'; } }
// `carried.txt` begins with a word that changes with the files, then names one to a line. They are copied out when that
// word differs from the one kept beside them, since the game reads its folder and not the inside of an app.
static int unpack(const char *base) {
  char path[1024]; size_t n = 0, had = 0; snprintf(path, sizeof path, "%scarried.txt", base);
  char *list = SDL_LoadFile(path, &n), *mine = SDL_LoadFile("./carried.txt", &had);
  if (!list) { fprintf(stderr, "phone: no list of files: %s\n", SDL_GetError()); SDL_free(mine); return 1; }
  size_t w = strcspn(list, "\n"); int same = mine && had >= w && !strncmp(list, mine, w + 1); SDL_free(mine); if (same) { SDL_free(list); return 1; }
  int bad = 0; char *copy = SDL_strdup(list);
  for (char *l = strchr(copy, '\n'); l && *++l;) {
    char *e = strchr(l, '\n'); if (e) *e = 0;
    size_t k = 0; snprintf(path, sizeof path, "%s%s", base, l); void *d = SDL_LoadFile(path, &k);
    snprintf(path, sizeof path, "./%s", l); folders(path);
    if (!d || !SDL_SaveFile(path, d, k)) { fprintf(stderr, "phone: %s: %s\n", l, SDL_GetError()); bad++; }
    SDL_free(d); l = e;
  }
  if (!bad) SDL_SaveFile("./carried.txt", list, n); // last, so one cut short starts over
  SDL_free(copy); SDL_free(list); return !bad;
}
int32_t hy_ready(void) {
  if (getenv("BLOODCRAFT_NO_SCREEN")) return 1; // tools/phone/serve.c
#ifdef __ANDROID__
  const char *home = SDL_GetAndroidInternalStoragePath(), *base = "";
#else
  char *home = SDL_GetPrefPath("bloodcraft.app", "Bloodcraft"); const char *base = SDL_GetBasePath();
#endif
  if (!home || chdir(home)) { SDL_Log("phone: no folder to keep things in: %s", SDL_GetError()); return 0; }
  hear(); meet_java(); hs_anew = anew; hs_teller = tell; hs_warmth = warmth; hs_rater = rate;
#ifdef __ANDROID__
  hs_sharer = share;
#endif
  SDL_SetHint(SDL_HINT_ORIENTATIONS, "LandscapeLeft LandscapeRight"); SDL_SetHint(SDL_HINT_ANDROID_TRAP_BACK_BUTTON, "1");
  SDL_SetHint(SDL_HINT_IOS_HIDE_HOME_INDICATOR, "2"); // a swipe in from the edge is part of the game; two of them leave it
  // Android calls everything with a few arrow keys a controller: a keyboard, a remote, a fingerprint reader one can swipe on.
  // Those are keys. A controller has a stick or a cross of its own.
  SDL_SetHint(SDL_HINT_TV_REMOTE_AS_JOYSTICK, "0");
  // A folder of its own for what is only needed while the game runs.
  mkdir("tmp", 0700); char tmp[1024]; snprintf(tmp, sizeof tmp, "%s/tmp", home);
  setenv("HOME", home, 1); setenv("BLOODCRAFT_HOME", ".", 0); setenv("TMPDIR", tmp, 1); setenv("XDG_RUNTIME_DIR", tmp, 1);
  if (!unpack(base)) fprintf(stderr, "phone: some files that belong to the game are missing\n");
  return 1;
}
