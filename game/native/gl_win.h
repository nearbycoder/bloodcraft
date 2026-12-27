// Windows links nothing newer than OpenGL 1.1, so every later call the game makes is looked up once its context is there.
// A call that isn't in this list doesn't link on Windows: add its name.
#pragma once
#define GL_GLEXT_PROTOTYPES
#include <SDL3/SDL_opengl.h>
#include <SDL3/SDL_opengl_glext.h>
#undef near
#undef far
#undef NEAR
#undef FAR
#define NEAR
#define FAR
#define GL_CALLS(X) \
  X(glActiveTexture) X(glAttachShader) X(glBeginQuery) X(glBindBuffer) X(glBindBufferBase) X(glBindFramebuffer) X(glBindSampler) X(glBindVertexArray) \
  X(glBlendColor) X(glBlendFuncSeparate) X(glBlitFramebuffer) X(glBufferData) X(glBufferSubData) X(glCheckFramebufferStatus) X(glClientWaitSync) X(glCompileShader) \
  X(glCopyBufferSubData) X(glCopyTexSubImage3D) X(glCreateProgram) X(glCreateShader) X(glDeleteBuffers) X(glDeleteFramebuffers) X(glDeleteProgram) X(glDeleteShader) X(glDeleteSync) X(glDeleteVertexArrays) \
  X(glDetachShader) X(glDisableVertexAttribArray) X(glDrawArraysInstanced) X(glDrawElementsInstanced) X(glDrawBuffers) X(glDrawElementsBaseVertex) X(glEnableVertexAttribArray) X(glEndQuery) X(glFenceSync) \
  X(glFramebufferTexture2D) X(glFramebufferTextureLayer) X(glGenBuffers) X(glGenFramebuffers) X(glGenQueries) X(glGenSamplers) X(glGenVertexArrays) \
  X(glGenerateMipmap) X(glGetActiveUniform) X(glGetFramebufferAttachmentParameteriv) X(glGetProgramInfoLog) X(glGetProgramiv) X(glGetQueryObjectiv) X(glGetQueryObjectui64v) X(glGetQueryObjectuiv) X(glGetShaderInfoLog) X(glGetShaderiv) \
  X(glGetUniformBlockIndex) X(glGetUniformLocation) X(glGetUniformiv) X(glGetVertexAttribiv) X(glIsProgram) X(glLinkProgram) X(glMapBuffer) X(glMapBufferRange) X(glMultiDrawElementsBaseVertex) X(glQueryCounter) X(glSamplerParameteri) \
  X(glShaderSource) X(glTexBuffer) X(glTexImage3D) X(glTexSubImage3D) X(glUniform1i) X(glUniform3i) X(glUniform4f) X(glUniformBlockBinding) \
  X(glUniformMatrix4fv) X(glUnmapBuffer) X(glUseProgram) X(glValidateProgram) X(glVertexAttrib4f) X(glVertexAttribDivisor) X(glVertexAttribIPointer) X(glVertexAttribPointer)
#define X(f) extern __typeof__(&f) win_##f;
GL_CALLS(X)
#undef X
// Looks them all up. The name of the first one the driver lacks, or NULL.
const char *gl_ready(void);
#ifndef GL_WIN_ITSELF
#define glActiveTexture win_glActiveTexture
#define glAttachShader win_glAttachShader
#define glBeginQuery win_glBeginQuery
#define glBindBuffer win_glBindBuffer
#define glBindBufferBase win_glBindBufferBase
#define glBindFramebuffer win_glBindFramebuffer
#define glBindSampler win_glBindSampler
#define glBindVertexArray win_glBindVertexArray
#define glBlendColor win_glBlendColor
#define glBlendFuncSeparate win_glBlendFuncSeparate
#define glBlitFramebuffer win_glBlitFramebuffer
#define glBufferData win_glBufferData
#define glBufferSubData win_glBufferSubData
#define glCheckFramebufferStatus win_glCheckFramebufferStatus
#define glClientWaitSync win_glClientWaitSync
#define glCompileShader win_glCompileShader
#define glCopyBufferSubData win_glCopyBufferSubData
#define glCopyTexSubImage3D win_glCopyTexSubImage3D
#define glCreateProgram win_glCreateProgram
#define glCreateShader win_glCreateShader
#define glDeleteBuffers win_glDeleteBuffers
#define glDeleteFramebuffers win_glDeleteFramebuffers
#define glDeleteProgram win_glDeleteProgram
#define glDeleteShader win_glDeleteShader
#define glDeleteSync win_glDeleteSync
#define glDetachShader win_glDetachShader
#define glDeleteVertexArrays win_glDeleteVertexArrays
#define glDisableVertexAttribArray win_glDisableVertexAttribArray
#define glDrawArraysInstanced win_glDrawArraysInstanced
#define glDrawElementsInstanced win_glDrawElementsInstanced
#define glDrawBuffers win_glDrawBuffers
#define glDrawElementsBaseVertex win_glDrawElementsBaseVertex
#define glEnableVertexAttribArray win_glEnableVertexAttribArray
#define glEndQuery win_glEndQuery
#define glFenceSync win_glFenceSync
#define glFramebufferTexture2D win_glFramebufferTexture2D
#define glFramebufferTextureLayer win_glFramebufferTextureLayer
#define glGenBuffers win_glGenBuffers
#define glGenFramebuffers win_glGenFramebuffers
#define glGenQueries win_glGenQueries
#define glGenSamplers win_glGenSamplers
#define glGenVertexArrays win_glGenVertexArrays
#define glGenerateMipmap win_glGenerateMipmap
#define glGetActiveUniform win_glGetActiveUniform
#define glGetFramebufferAttachmentParameteriv win_glGetFramebufferAttachmentParameteriv
#define glGetProgramInfoLog win_glGetProgramInfoLog
#define glGetProgramiv win_glGetProgramiv
#define glGetQueryObjectiv win_glGetQueryObjectiv
#define glGetQueryObjectui64v win_glGetQueryObjectui64v
#define glGetQueryObjectuiv win_glGetQueryObjectuiv
#define glGetShaderInfoLog win_glGetShaderInfoLog
#define glGetShaderiv win_glGetShaderiv
#define glGetUniformBlockIndex win_glGetUniformBlockIndex
#define glGetUniformLocation win_glGetUniformLocation
#define glGetUniformiv win_glGetUniformiv
#define glGetVertexAttribiv win_glGetVertexAttribiv
#define glIsProgram win_glIsProgram
#define glLinkProgram win_glLinkProgram
#define glMapBuffer win_glMapBuffer
#define glMapBufferRange win_glMapBufferRange
#define glMultiDrawElementsBaseVertex win_glMultiDrawElementsBaseVertex
#define glQueryCounter win_glQueryCounter
#define glSamplerParameteri win_glSamplerParameteri
#define glShaderSource win_glShaderSource
#define glTexBuffer win_glTexBuffer
#define glTexImage3D win_glTexImage3D
#define glTexSubImage3D win_glTexSubImage3D
#define glUniform1i win_glUniform1i
#define glUniform3i win_glUniform3i
#define glUniform4f win_glUniform4f
#define glUniformBlockBinding win_glUniformBlockBinding
#define glUniformMatrix4fv win_glUniformMatrix4fv
#define glUnmapBuffer win_glUnmapBuffer
#define glUseProgram win_glUseProgram
#define glValidateProgram win_glValidateProgram
#define glVertexAttrib4f win_glVertexAttrib4f
#define glVertexAttribDivisor win_glVertexAttribDivisor
#define glVertexAttribIPointer win_glVertexAttribIPointer
#define glVertexAttribPointer win_glVertexAttribPointer
#endif
