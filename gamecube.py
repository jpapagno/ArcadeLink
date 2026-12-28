"""Dolphin's libretro OpenGL display, owned by the emulator worker."""
import ctypes as c
import glfw
import numpy as np
from OpenGL import GL

P = c.c_void_p
Callback = c.CFUNCTYPE(None)
Framebuffer = c.CFUNCTYPE(c.c_size_t)
ProcAddress = c.CFUNCTYPE(P, c.c_char_p)

class Hardware(c.Structure):
    _fields_ = [
        ('context_type',c.c_int),('reset',Callback),('framebuffer',Framebuffer),
        ('proc_address',ProcAddress),('depth',c.c_bool),('stencil',c.c_bool),
        ('bottom_left',c.c_bool),('major',c.c_uint),('minor',c.c_uint),
        ('cache_context',c.c_bool),('destroy',Callback),('debug',c.c_bool)
    ]

class Display:
    def __init__(self):
        if not glfw.init():
            raise RuntimeError('GLFW initialization failed')
        glfw.window_hint(glfw.VISIBLE,glfw.FALSE)
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR,4)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR,5)
        glfw.window_hint(glfw.OPENGL_PROFILE,glfw.OPENGL_CORE_PROFILE)
        self.window = glfw.create_window(640,528,'Arcade Link Dolphin',None,None)
        if not self.window:
            glfw.terminate()
            raise RuntimeError('Dolphin requires an OpenGL context')
        glfw.make_context_current(self.window)
        self.hw = None
        self.fbo = GL.glGenFramebuffers(1)
        self.texture = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D,self.texture)
        GL.glTexImage2D(GL.GL_TEXTURE_2D,0,GL.GL_RGBA8,640,528,0,GL.GL_RGBA,GL.GL_UNSIGNED_BYTE,None)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER,self.fbo)
        GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER,GL.GL_COLOR_ATTACHMENT0,GL.GL_TEXTURE_2D,self.texture,0)
        if GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER)!=GL.GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError('Dolphin framebuffer unavailable')
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER,0)
        self.get_fbo = Framebuffer(lambda:self.fbo)
        self.get_proc = ProcAddress(lambda name: glfw.get_proc_address(name.decode('ascii')))

    def configure(self,ptr):
        hw = Hardware.from_address(ptr)
        if hw.context_type not in (1,3):
            return False
        hw.framebuffer = self.get_fbo
        hw.proc_address = self.get_proc
        self.hw = Hardware.from_buffer_copy(hw)
        return True

    def start(self):
        if not self.hw:
            raise RuntimeError('Dolphin did not request OpenGL')
        self.hw.reset()

    def read(self,w,h):
        if not 0<w<=640 or not 0<h<=528:
            raise ValueError('Unexpected Dolphin frame size')
        previous = GL.glGetIntegerv(GL.GL_READ_FRAMEBUFFER_BINDING)
        GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER,self.fbo)
        try:
            raw = GL.glReadPixels(0,0,w,h,GL.GL_BGRA,GL.GL_UNSIGNED_BYTE)
            image = np.frombuffer(raw,'u1').reshape(h,w,4)
            return image[::-1].copy() if self.hw.bottom_left else image
        finally:
            GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER,previous)

    def close(self):
        if self.hw and self.hw.destroy:
            self.hw.destroy()
        glfw.destroy_window(self.window)
        glfw.terminate()
