// OpenGL for the files beside this one, whatever the system. Include it after SDL.
#pragma once
#ifdef _WIN32
#include "gl_win.h"
#else
#ifndef GL_GLEXT_PROTOTYPES
#define GL_GLEXT_PROTOTYPES
#endif
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
// Linux and macOS link every call. NULL: none is missing.
static inline const char *gl_ready(void) { return 0; }
#endif
